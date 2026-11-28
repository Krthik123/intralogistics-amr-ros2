"""MQTT connection for the bridge: subscribes to order and instantActions, publishes state and connection.

Uses paho-mqtt 2.x (pinned in projects/poc-shared/dashboard/requirements.txt). The connection is
asynchronous and retries by itself, so the robot keeps running while the broker is down.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Callable

import paho.mqtt.client as mqtt

from .config import BridgeConfig

log = logging.getLogger("amr_vda5050.mqtt")
KEEPALIVE_S = 60
GOODBYE_TIMEOUT_S = 2.0  # bounded wait for the OFFLINE goodbye on shutdown
QOS = 1  # every VDA 5050 topic in contracts/mqtt_topics.json is qos 1


class MqttLink:
    def __init__(
        self,
        config: BridgeConfig,
        on_message: Callable[[str, bytes], None],
        on_connected: Callable[[], None],
        will_payload: dict[str, Any],
    ) -> None:
        self._config = config
        self._on_message = on_message
        self._on_connected = on_connected
        client_id = f"vda5050-{config.manufacturer}-{config.serial_number}"
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        self._client.will_set(config.topics["connection"], json.dumps(will_payload), qos=QOS, retain=True)
        self._client.on_connect = self._handle_connect
        self._client.on_message = self._handle_message

    def start(self) -> None:
        self._client.connect_async(self._config.broker_host, self._config.broker_port, keepalive=KEEPALIVE_S)
        self._client.loop_start()

    def stop(self, goodbye: dict[str, Any] | None = None) -> None:
        """Say goodbye (retained OFFLINE on the connection topic), disconnect, then stop the network thread.

        paho docs: the will is "NOT send if the client disconnect cleanly", and loop_stop "don't guarantee
        that publish packet are sent, use wait_for_publish", so the goodbye is waited for (bounded) first.
        """
        if goodbye is not None:
            try:
                info = self._client.publish(self._config.topics["connection"], json.dumps(goodbye), qos=QOS, retain=True)
                info.wait_for_publish(timeout=GOODBYE_TIMEOUT_S)
                if not info.is_published():
                    log.warning("OFFLINE goodbye not confirmed by the broker within %.1f s", GOODBYE_TIMEOUT_S)
            except (RuntimeError, ValueError) as error:  # paho raises these when not connected or queue full
                log.warning("could not publish the OFFLINE goodbye: %s", error)
        self._client.disconnect()
        self._client.loop_stop()

    def publish(self, topic: str, payload: dict[str, Any], retain: bool) -> None:
        self._client.publish(topic, json.dumps(payload), qos=QOS, retain=retain)

    def _handle_connect(self, client: mqtt.Client, userdata: Any, flags: Any, reason_code: Any, properties: Any) -> None:
        if reason_code.is_failure:
            log.warning("broker refused the connection: %s", reason_code)
            return
        for kind in ("order", "instantActions"):
            client.subscribe(self._config.topics[kind], qos=QOS)
        self._on_connected()

    def _handle_message(self, client: mqtt.Client, userdata: Any, message: mqtt.MQTTMessage) -> None:
        self._on_message(message.topic, message.payload)
