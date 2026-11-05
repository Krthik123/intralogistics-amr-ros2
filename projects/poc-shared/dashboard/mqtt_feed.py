"""Keeps the latest message of each topic the dashboard shows, and publishes the dashboard's orders.

Subscribes to the POC1 state and metrics topics and to the VDA 5050 state and connection topics of
the AMR. paho-mqtt 2.x runs in its own thread; reads and writes go through one lock.
"""

from __future__ import annotations

import json
import logging
import threading
import uuid
from typing import Any

import paho.mqtt.client as mqtt

from amr_vda5050.config import BridgeConfig

log = logging.getLogger("dashboard.mqtt")
QOS = 1  # every topic in contracts/mqtt_topics.json is qos 1


class MqttFeed:
    def __init__(self, config: BridgeConfig, poc1_state_topic: str, metrics_topic: str) -> None:
        self._config = config
        self._metrics_topic = metrics_topic
        self._subscriptions = (poc1_state_topic, metrics_topic, config.topics["state"], config.topics["connection"])
        self._lock = threading.Lock()
        self._latest: dict[str, dict[str, Any]] = {}
        self._metrics: dict[str, dict[str, Any]] = {}
        self._connected = False
        client_id = f"dashboard-{uuid.uuid4().hex[:8]}"
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        self._client.on_connect = self._handle_connect
        self._client.on_disconnect = self._handle_disconnect
        self._client.on_message = self._handle_message

    def start(self) -> None:
        self._client.connect_async(self._config.broker_host, self._config.broker_port, keepalive=60)
        self._client.loop_start()

    def stop(self) -> None:
        self._client.loop_stop()
        self._client.disconnect()

    @property
    def connected(self) -> bool:
        with self._lock:
            return self._connected

    def publish(self, topic: str, payload: dict[str, Any], retain: bool = False) -> None:
        self._client.publish(topic, json.dumps(payload), qos=QOS, retain=retain)

    def latest(self, topic: str) -> dict[str, Any] | None:
        with self._lock:
            found = self._latest.get(topic)
            return dict(found) if found is not None else None

    def metrics(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {source: dict(value) for source, value in self._metrics.items()}

    def _handle_connect(self, client: mqtt.Client, userdata: Any, flags: Any, reason_code: Any, properties: Any) -> None:
        if reason_code.is_failure:
            log.warning("broker refused the dashboard connection: %s", reason_code)
            return
        for topic in self._subscriptions:
            client.subscribe(topic, qos=QOS)
        with self._lock:
            self._connected = True

    def _handle_disconnect(self, client: mqtt.Client, userdata: Any, flags: Any, reason_code: Any, properties: Any) -> None:
        with self._lock:
            self._connected = False

    def _handle_message(self, client: mqtt.Client, userdata: Any, message: mqtt.MQTTMessage) -> None:
        try:
            data = json.loads(message.payload)
        except (ValueError, UnicodeDecodeError):
            log.warning("ignored a message that is not JSON on %s", message.topic)
            return
        if not isinstance(data, dict):
            return
        with self._lock:
            if message.topic == self._metrics_topic:
                self._metrics[str(data.get("source", "unknown"))] = data
            else:
                self._latest[message.topic] = data
