"""Join messages for block J1: the AMR docks at the arm station and hands a tote over.

Both sides build their MQTT payloads here, so the AMR side (POC2) and the arm-station
side (POC1) cannot drift apart. Field names and allowed values come from
projects/poc-shared/contracts/mqtt_topics.json; the hand-off rule comes from
projects/poc-shared/contracts/decisions.yaml (key j1_hand_off_order).

Nothing in this file opens a network connection. It only builds and checks dictionaries.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

CONTRACTS = Path(__file__).resolve().parents[1] / "contracts"

_TOPICS = json.loads((CONTRACTS / "mqtt_topics.json").read_text(encoding="utf-8"))
_DECISIONS = yaml.safe_load((CONTRACTS / "decisions.yaml").read_text(encoding="utf-8"))

ORDER_TOPIC = "omnisort/order"
STATE_TOPIC = "omnisort/state"
BROKER = _TOPICS["broker"]  # host and port of the Mosquitto broker

ORDER_SOURCES = ("dashboard", "amr")
# The status words of omnisort/state, as listed in mqtt_topics.json.
STATE_STATUSES = ("idle", "planning", "executing", "checking", "retrying", "done", "failed")
HAND_OFF_CHOICES = ("amr_docks_then_sends_order", "arm_ready_then_amr_sends")

# The arm station announces itself on omnisort/state with this order_id, because no order exists yet.
READY_ORDER_ID = "arm-station"


def utc_now_iso() -> str:
    """Current time as ISO 8601 UTC with a trailing Z, for example 2026-11-05T06:00:00Z."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _check_iso_utc(value: str, field: str) -> None:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError(f"{field} must be ISO 8601 UTC ending in Z, got {value!r}")
    try:
        datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as error:
        raise ValueError(f"{field} is not a valid time: {value!r}") from error


def build_amr_order(order_id: str, text: str, sent_at: str | None = None) -> dict[str, Any]:
    """The omnisort/order payload the AMR sends once it is docked at the arm station."""
    order = {
        "order_id": order_id,
        "text": text,
        "source": "amr",
        "sent_at": sent_at or utc_now_iso(),
    }
    return validate_order(order)


def validate_order(payload: dict[str, Any]) -> dict[str, Any]:
    """Check an omnisort/order payload against the contract. Returns it unchanged, or raises ValueError."""
    expected = {"order_id", "text", "source", "sent_at"}
    if set(payload) != expected:
        raise ValueError(f"order fields must be exactly {sorted(expected)}, got {sorted(payload)}")
    for field in ("order_id", "text"):
        if not isinstance(payload[field], str) or not payload[field].strip():
            raise ValueError(f"{field} must be a non-empty string")
    if payload["source"] not in ORDER_SOURCES:
        raise ValueError(f"source must be one of {ORDER_SOURCES}, got {payload['source']!r}")
    _check_iso_utc(payload["sent_at"], "sent_at")
    return payload


def build_station_state(
    order_id: str,
    status: str,
    retries: int = 0,
    sub_task: dict[str, str] | None = None,
    updated_at: str | None = None,
) -> dict[str, Any]:
    """The omnisort/state payload the arm station publishes (retained, QoS 1)."""
    if status not in STATE_STATUSES:
        raise ValueError(f"status must be one of {STATE_STATUSES}, got {status!r}")
    if retries < 0:
        raise ValueError("retries cannot be negative")
    state = {
        "order_id": order_id,
        "status": status,
        "sub_task": sub_task,
        "retries": retries,
        "updated_at": updated_at or utc_now_iso(),
    }
    return state


def hand_off_order() -> str:
    """Which side moves first at the hand-off, read from decisions.yaml (Karthik's choice in J1)."""
    choice = _DECISIONS["j1_hand_off_order"]
    if choice not in HAND_OFF_CHOICES:
        raise ValueError(f"j1_hand_off_order must be one of {HAND_OFF_CHOICES}, got {choice!r}")
    return choice


def may_send_order(state: dict[str, Any] | None, hand_off: str) -> bool:
    """AMR-side rule: may the docked AMR send its order now?

    amr_docks_then_sends_order: yes, as soon as the AMR is docked (state is not needed).
    arm_ready_then_amr_sends: only after the station has announced idle on omnisort/state.
    """
    if hand_off == "amr_docks_then_sends_order":
        return True
    if hand_off == "arm_ready_then_amr_sends":
        return state is not None and state.get("status") == "idle" and state.get("order_id") == READY_ORDER_ID
    raise ValueError(f"unknown hand-off order: {hand_off!r}")
