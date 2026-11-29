"""The VDA 5050 bridge core: takes orders and instant actions from MQTT, reports the robot's state.

This file has no ROS import, so the tests run it on any PC. The ROS node (ros_node.py) feeds it
the robot's pose and battery, takes the next goal from it, and reports when a goal is reached or fails.
The bridge never drives the robot itself: it hands one station at a time to the ROS side.
"""

from __future__ import annotations

import json
import logging
import threading
from datetime import datetime
from typing import Any, Callable

from .config import BridgeConfig
from .messages import (
    EdgeGoal,
    HeaderCounter,
    NodeGoal,
    Pose,
    RobotStatus,
    build_connection,
    build_state,
    make_error,
    parse_instant_actions,
    parse_order,
)

log = logging.getLogger("amr_vda5050.bridge")

PublishFn = Callable[[str, dict[str, Any], bool], None]  # topic, payload, retain
SUPPORTED_INSTANT_ACTIONS = ("cancelOrder", "startPause", "stopPause", "clearInstantActions")  # the rest is FAILED
# VDA 5050 3.0.0 section 6.2.3: startPause "Activates the pause mode"; stopPause "Deactivates the pause mode.
# Movement and all other actions will be resumed (if any)". The state's `paused` field reports which mode is on.
# state.schema: instant action states "are kept in the state until restart or action clearInstantActions is
# executed", so clearInstantActions is supported to keep that list from growing for a whole shift.


class VdaBridge:
    """Holds the order and the robot status, and publishes the state through `publish`."""

    def __init__(self, config: BridgeConfig, publish: PublishFn, clock: Callable[[], datetime] | None = None) -> None:
        self._config = config
        self._publish = publish
        self._clock = clock
        self._state_counter = HeaderCounter()
        self._connection_counter = HeaderCounter()
        self._status = RobotStatus()
        self._pending: list[NodeGoal] = []  # released nodes not yet reached, in sequence order
        self._pending_edges: list[EdgeGoal] = []
        self._goal_sent = False  # True once the ROS side has taken pending[0]
        self._cancel_requested = False
        self._pause_requested = False  # True until the ROS side has stopped the robot for a startPause
        self._lock = threading.RLock()

    # ----- connection -------------------------------------------------------------------

    def connection_will(self) -> dict[str, Any]:
        """The CONNECTION_BROKEN message the broker publishes for us if we drop off without saying goodbye.

        VDA 5050 3.0.0 connection.schema: "The last will message is to be configured with the connection
        state set to CONNECTIONBROKEN" (enum value CONNECTION_BROKEN); OFFLINE means "gone offline in a
        coordinated way", which is what `connection_goodbye` sends.
        """
        return build_connection(HeaderCounter(), self._config, "CONNECTION_BROKEN", self._clock_now())

    def connection_goodbye(self) -> dict[str, Any]:
        """The OFFLINE message we publish ourselves, retained, on an orderly shutdown.

        The broker does not send the last will on a clean disconnect, so without this the retained ONLINE
        from this run would stay on the broker and the next run's dashboard would read it as live.
        """
        return build_connection(self._connection_counter, self._config, "OFFLINE", self._clock_now())

    def announce_online(self) -> None:
        """Publish ONLINE, retained, once the broker accepts our connection."""
        payload = build_connection(self._connection_counter, self._config, "ONLINE", self._clock_now())
        self._publish(self._config.topics["connection"], payload, True)

    # ----- incoming messages --------------------------------------------------------------

    def handle_message(self, topic: str, payload_bytes: bytes) -> None:
        """Entry point for every MQTT message the bridge subscribed to. Never raises."""
        try:
            data = json.loads(payload_bytes)
        except (ValueError, UnicodeDecodeError) as error:
            self._reject("messageError", f"invalid JSON on {topic}: {error}")
            return
        if topic == self._config.topics["order"]:
            self.handle_order(data)
        elif topic == self._config.topics["instantActions"]:
            self.handle_instant_actions(data)

    def handle_order(self, data: Any) -> None:
        """Accept a new order, or an update of the running order with a higher orderUpdateId; reject the rest."""
        try:
            order = parse_order(data, recipient=self._config)
        except ValueError as error:
            self._reject("orderError", str(error), _order_references(data))
            return
        # order.schema, orderUpdateId: "If an order update is rejected, this field shall be passed in the rejection
        # message", so every rejection names the orderId and orderUpdateId in errorReferences.
        refs = {"orderId": order.order_id, "orderUpdateId": str(order.order_update_id)}
        with self._lock:
            same_order = order.order_id == self._status.order_id and self._status.order_id != ""
            if same_order and order.order_update_id <= self._status.order_update_id:
                self._reject_locked("orderUpdateError", "orderUpdateId must increase for the same orderId", refs)
                return
            if not same_order and self._pending:
                self._reject_locked("orderError", f"order {self._status.order_id} is still running", refs)
                return
            released_nodes = sorted((n for n in order.nodes if n.released), key=lambda n: n.sequence_id)
            released_edges = sorted((e for e in order.edges if e.released), key=lambda e: e.sequence_id)
            if not released_nodes:
                self._reject_locked("orderError", "order has no released node", refs)
                return
            if any(not node.has_position for node in released_nodes):
                self._reject_locked("orderError", "a released node has no nodePosition", refs)
                return
            if any(node.actions for node in released_nodes) or any(edge.actions for edge in released_edges):
                self._reject_locked("orderError", "node and edge actions are not supported by this bridge yet", refs)
                return
            self._accept_locked(order.order_id, order.order_update_id, same_order, released_nodes, released_edges)

    def handle_instant_actions(self, data: Any) -> None:
        """Run the SUPPORTED_INSTANT_ACTIONS; every other instant action is reported FAILED, never ignored silently."""
        try:
            actions = parse_instant_actions(data, recipient=self._config)
        except ValueError as error:
            self._reject("instantActionError", str(error))
            return
        with self._lock:
            for action in actions:
                if action.action_type == "cancelOrder":
                    self._cancel_order_locked()
                    status = "FINISHED"
                elif action.action_type == "startPause":
                    self._start_pause_locked()
                    status = "FINISHED"
                elif action.action_type == "stopPause":
                    self._stop_pause_locked()
                    status = "FINISHED"
                elif action.action_type == "clearInstantActions":
                    # Empty the list (its own entry is added below, so the fleet sees the clear was done)
                    # and drop the instant action warning that belonged to the cleared actions.
                    self._status.instant_action_states.clear()
                    self._status.errors = [e for e in self._status.errors if e["errorType"] != "instantActionError"]
                    status = "FINISHED"
                else:
                    status = "FAILED"
                    # One instantActionError at a time (the newest), not one per action forever: state.schema
                    # says the errors list holds "All active errors"; every FAILED action stays in
                    # instantActionStates anyway.
                    self._status.errors = [e for e in self._status.errors if e["errorType"] != "instantActionError"]
                    self._status.errors.append(
                        make_error(
                            "instantActionError",
                            "WARNING",
                            f"{action.action_type} is not supported",
                            {"actionId": action.action_id},
                        )
                    )
                self._status.instant_action_states.append(
                    {
                        "actionId": action.action_id,
                        "actionType": action.action_type,
                        "actionStatus": status,
                    }
                )
            self._publish_state_locked()

    # ----- called by the ROS side ---------------------------------------------------------

    def take_next_goal(self) -> NodeGoal | None:
        """Return the next station to drive to, once. Returns None when nothing is waiting or the robot is paused."""
        with self._lock:
            if self._pending and not self._goal_sent and not self._cancel_requested and not self._status.paused:
                self._goal_sent = True
                return self._pending[0]
            return None

    def take_cancel_request(self) -> bool:
        """True once after a cancelOrder, so the ROS side can cancel its navigation goal."""
        with self._lock:
            requested, self._cancel_requested = self._cancel_requested, False
            return requested

    def take_pause_request(self) -> bool:
        """True once after a startPause, so the ROS side can stop the robot (cancel its Nav2 goal)."""
        with self._lock:
            requested, self._pause_requested = self._pause_requested, False
            return requested

    def on_goal_reached(self, node_id: str) -> bool:
        """Mark the node as passed. Returns False when it was not the node the bridge was waiting for."""
        with self._lock:
            if not self._pending or self._pending[0].node_id != node_id:
                return False
            node = self._pending.pop(0)
            self._goal_sent = False
            self._status.last_node_id = node.node_id
            self._status.last_node_sequence_id = node.sequence_id
            self._pending_edges = [edge for edge in self._pending_edges if edge.sequence_id > node.sequence_id]
            if not self._pending:
                self._status.driving = False
            self._refresh_states_locked()
            self._publish_state_locked()
            return True

    def on_goal_failed(self, node_id: str, reason: str) -> None:
        """A navigation goal failed. The order stops with a CRITICAL error; retries belong to the mission node."""
        with self._lock:
            self._status.errors.append(
                make_error("navigationError", "CRITICAL", f"goal {node_id} failed: {reason}", {"nodeId": node_id})
            )
            self._pending.clear()
            self._pending_edges.clear()
            self._goal_sent = False
            self._status.driving = False
            self._refresh_states_locked()
            self._publish_state_locked()

    def on_pose(self, x: float, y: float, theta: float, localized: bool) -> None:
        with self._lock:
            self._status.position = Pose(x, y, theta)
            self._status.localized = localized

    def on_battery(self, state_of_charge: float, charging: bool) -> None:
        if not 0.0 <= state_of_charge <= 100.0:
            raise ValueError("state_of_charge must be between 0 and 100 percent")
        with self._lock:
            self._status.state_of_charge = float(state_of_charge)
            self._status.charging = charging

    def on_driving(self, driving: bool) -> None:
        with self._lock:
            self._status.driving = driving

    def set_warning(self, error_type: str, description: str | None) -> None:
        """Show a WARNING error while the problem lasts (description given) and remove it when it is fixed (None)."""
        with self._lock:
            self._status.errors = [e for e in self._status.errors if e["errorType"] != error_type]
            if description is not None:
                self._status.errors.append(make_error(error_type, "WARNING", description))

    def publish_state(self) -> None:
        with self._lock:
            self._publish_state_locked()

    def snapshot(self) -> dict[str, Any]:
        """The state message as it would be published now, for tests and the status page."""
        with self._lock:
            return build_state(self._state_counter, self._config, self._status, self._clock_now())

    # ----- internals (call with the lock held) ----------------------------------------------

    def _clock_now(self) -> datetime | None:
        return self._clock() if self._clock else None

    def _accept_locked(
        self,
        order_id: str,
        order_update_id: int,
        same_order: bool,
        released_nodes: list[NodeGoal],
        released_edges: list[EdgeGoal],
    ) -> None:
        if not same_order:
            self._status.last_node_id = ""  # a new order starts from the robot's current place
            self._status.last_node_sequence_id = 0
        already_reached = self._status.last_node_id != ""
        if same_order and already_reached:
            released_nodes = [n for n in released_nodes if n.sequence_id > self._status.last_node_sequence_id]
            released_edges = [e for e in released_edges if e.sequence_id > self._status.last_node_sequence_id]
        self._status.order_id = order_id
        self._status.order_update_id = order_update_id
        self._status.errors = [e for e in self._status.errors if e["errorType"] not in _ORDER_ERROR_TYPES]
        self._pending = released_nodes
        self._pending_edges = released_edges
        self._goal_sent = False
        self._status.driving = bool(released_nodes) and not self._status.paused
        self._refresh_states_locked()
        self._publish_state_locked()

    def _cancel_order_locked(self) -> None:
        self._pending.clear()
        self._pending_edges.clear()
        self._goal_sent = False
        self._cancel_requested = True
        self._status.driving = False
        self._refresh_states_locked()

    def _start_pause_locked(self) -> None:
        """Pause: the robot stops but keeps its order; the current station is handed out again on stopPause."""
        if self._status.paused:
            return  # already paused: nothing more to stop
        self._status.paused = True
        self._pause_requested = True
        self._goal_sent = False  # the Nav2 goal is cancelled, so pending[0] must be sent again after the pause
        self._status.driving = False

    def _stop_pause_locked(self) -> None:
        """Resume: take_next_goal hands out the station the robot was driving to before the pause."""
        if not self._status.paused:
            return  # not paused: stopPause has nothing to resume
        self._status.paused = False
        self._status.driving = bool(self._pending)

    def _refresh_states_locked(self) -> None:
        self._status.node_states = [
            {
                "nodeId": node.node_id,
                "sequenceId": node.sequence_id,
                "released": node.released,
                "nodePosition": {"x": node.x, "y": node.y, "theta": node.theta, "mapId": "map"},
            }
            for node in self._pending
        ]
        self._status.edge_states = [
            {"edgeId": edge.edge_id, "sequenceId": edge.sequence_id, "released": edge.released}
            for edge in self._pending_edges
        ]

    def _reject(self, error_type: str, description: str, references: dict[str, str] | None = None) -> None:
        with self._lock:
            self._reject_locked(error_type, description, references)

    def _reject_locked(self, error_type: str, description: str, references: dict[str, str] | None = None) -> None:
        log.warning("rejected: %s", description)
        self._status.errors = [e for e in self._status.errors if e["errorType"] != error_type]
        self._status.errors.append(make_error(error_type, "WARNING", description, references))
        self._publish_state_locked()

    def _publish_state_locked(self) -> None:
        payload = build_state(self._state_counter, self._config, self._status, self._clock_now())
        self._publish(self._config.topics["state"], payload, False)


# Cleared when a new order is accepted. messageError (bad JSON) is here too, so an old bad message does not stay
# in "All active errors" (state.schema) for the rest of the shift.
_ORDER_ERROR_TYPES = ("orderError", "orderUpdateError", "navigationError", "messageError")


def _order_references(data: Any) -> dict[str, str] | None:
    """orderId and orderUpdateId of a message that failed its checks, when they are there to name."""
    if not isinstance(data, dict):
        return None
    refs = {key: str(data[key]) for key in ("orderId", "orderUpdateId") if key in data and isinstance(data[key], (str, int))}
    return refs or None
