"""FastAPI dashboard: send a POC1 order or an AMR order, and see the robot state and the metrics.

Run from projects/poc-shared (the broker must be up for live data; the page works without it):
    uvicorn dashboard.app:app --port 8000
Open http://127.0.0.1:8000 . Endpoints are listed in create_app below.
"""

from __future__ import annotations

import math
import sys
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Protocol

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
POC_SHARED = HERE.parent
CONTRACTS = POC_SHARED / "contracts"
AMR_PACKAGE_SRC = POC_SHARED.parent / "poc2-intralogistics-amr" / "ros2_ws" / "src" / "amr_vda5050"
for folder in (HERE, CONTRACTS, AMR_PACKAGE_SRC):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import poc1_types as contracts  # noqa: E402  (from contracts/, the names are not redefined here)
from amr_vda5050.config import BridgeConfig, load_bridge_config, load_decisions, load_mqtt_topics  # noqa: E402
from amr_vda5050.messages import HeaderCounter, Pose, build_order, now_iso  # noqa: E402
from mqtt_feed import MqttFeed  # noqa: E402

ROBOT_FIELD_NAMES = ("position", "battery_percent", "action_status", "errors", "driving")
ROBOT_FIELDS_DECISION = "p2_6_dashboard_robot_state"


class FeedLike(Protocol):
    connected: bool

    def start(self) -> None: ...
    def stop(self) -> None: ...
    def publish(self, topic: str, payload: dict[str, Any], retain: bool = False) -> None: ...
    def latest(self, topic: str) -> dict[str, Any] | None: ...
    def metrics(self) -> dict[str, dict[str, Any]]: ...


class PocOneOrderIn(BaseModel):
    text: str = Field(min_length=3, max_length=300)


class StationIn(BaseModel):
    x: float = Field(ge=-500.0, le=500.0, allow_inf_nan=False)  # metres on the warehouse map
    y: float = Field(ge=-500.0, le=500.0, allow_inf_nan=False)
    theta: float = Field(default=0.0, ge=-math.tau, le=math.tau, allow_inf_nan=False)  # radians


class AmrOrderIn(BaseModel):
    stations: list[StationIn] = Field(min_length=1, max_length=10)


def robot_fields() -> tuple[str, ...]:
    """Which robot values the page shows, from decisions.yaml (decision P2-6)."""
    chosen = tuple(load_decisions(POC_SHARED)[ROBOT_FIELDS_DECISION])
    unknown = [name for name in chosen if name not in ROBOT_FIELD_NAMES]
    if unknown:
        raise ValueError(f"{ROBOT_FIELDS_DECISION} names unknown field(s): {unknown}")
    return chosen


def summarize_robot(state: dict[str, Any] | None, fields: tuple[str, ...]) -> dict[str, Any] | None:
    """Pick the chosen values out of the VDA 5050 state message. None when no state has arrived yet."""
    if state is None:
        return None
    summary: dict[str, Any] = {}
    for name in fields:
        if name == "position":
            pose = state.get("mobileRobotPosition")
            summary[name] = None if pose is None else {key: pose[key] for key in ("x", "y", "theta", "localized")}
        elif name == "battery_percent":
            summary[name] = state["powerSupply"]["stateOfCharge"]
        elif name == "action_status":
            summary[name] = [action["actionStatus"] for action in state["actionStates"]]
        elif name == "errors":
            summary[name] = state["errors"]
        elif name == "driving":
            summary[name] = state["driving"]
    return summary


def create_app(feed: FeedLike | None = None, config: BridgeConfig | None = None) -> FastAPI:
    """Build the app. Tests pass a fake feed; uvicorn uses the module-level `app` with the real MQTT feed."""
    settings = config or load_bridge_config(POC_SHARED)
    topics = load_mqtt_topics(POC_SHARED)["topics"]
    omnisort_order_topic = "omnisort/order"
    omnisort_state_topic = "omnisort/state"
    metrics_topic = "dashboard/metrics"
    for name in (omnisort_order_topic, omnisort_state_topic, metrics_topic):
        if name not in topics:
            raise ValueError(f"mqtt_topics.json has no topic {name!r}")
    live_feed: FeedLike = feed or MqttFeed(settings, omnisort_state_topic, metrics_topic)
    fields = robot_fields()
    counter = HeaderCounter()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        live_feed.start()
        try:
            yield
        finally:
            live_feed.stop()

    app = FastAPI(title="POC dashboard", version="0.1.0", lifespan=lifespan)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(HERE / "index.html", media_type="text/html")

    @app.get("/api/config")
    def get_config() -> dict[str, Any]:
        return {
            "part_types": list(contracts.PART_TYPES),
            "destinations": list(contracts.DESTINATIONS),
            "robot_fields": list(fields),
            "links": {"foxglove": settings.foxglove_url, "rerun": settings.rerun_url},
        }

    @app.get("/api/status")
    def get_status() -> dict[str, Any]:
        state = live_feed.latest(settings.topics["state"])
        return {
            "broker_connected": live_feed.connected,
            "robot": summarize_robot(state, fields),
            "robot_connection": (live_feed.latest(settings.topics["connection"]) or {}).get("connectionState"),
            "poc1_state": live_feed.latest(omnisort_state_topic),
        }

    @app.get("/api/metrics")
    def get_metrics() -> dict[str, Any]:
        return {"sources": live_feed.metrics(), "broker_connected": live_feed.connected}

    @app.post("/api/orders", status_code=202)
    def send_poc1_order(body: PocOneOrderIn) -> dict[str, Any]:
        payload = {
            "order_id": str(uuid.uuid4()),
            "text": body.text,
            "source": "dashboard",
            "sent_at": now_iso(datetime.now(timezone.utc)),
        }
        live_feed.publish(omnisort_order_topic, payload, False)
        return payload

    @app.post("/api/amr/orders", status_code=202)
    def send_amr_order(body: AmrOrderIn) -> dict[str, Any]:
        stations = [Pose(item.x, item.y, item.theta) for item in body.stations]
        try:
            message = build_order(counter, settings, str(uuid.uuid4()), 0, stations)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        live_feed.publish(settings.topics["order"], message, False)
        return message

    return app


app = create_app()
