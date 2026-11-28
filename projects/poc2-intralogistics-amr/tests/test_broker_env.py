"""Tests for the broker address in amr_vda5050/config.py: MQTT_HOST / MQTT_PORT override mqtt_topics.json.

Why: inside the amr container the file's 127.0.0.1 is the container itself, so docker-compose.yml sets
MQTT_HOST=broker. These tests prove env wins when set and the file value is used when it is not.
Plain Python, no ROS, no broker. Run from the repo root:
    python3 -m pytest projects/poc2-intralogistics-amr/tests/test_broker_env.py -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

POC2 = Path(__file__).resolve().parents[1]
POC_SHARED = POC2.parent / "poc-shared"
sys.path.insert(0, str(POC2 / "ros2_ws" / "src" / "amr_vda5050"))

from amr_vda5050.config import broker_address, load_bridge_config  # noqa: E402

FILE_BROKER = json.loads((POC_SHARED / "contracts" / "mqtt_topics.json").read_text(encoding="utf-8"))["broker"]


@pytest.fixture
def no_broker_env(monkeypatch):
    monkeypatch.delenv("MQTT_HOST", raising=False)
    monkeypatch.delenv("MQTT_PORT", raising=False)


def test_env_unset_uses_the_file_values(no_broker_env):
    config = load_bridge_config(POC_SHARED)
    assert config.broker_host == FILE_BROKER["host"]
    assert config.broker_port == FILE_BROKER["port"]


def test_env_set_wins_over_the_file(monkeypatch):
    monkeypatch.setenv("MQTT_HOST", "broker")
    monkeypatch.setenv("MQTT_PORT", "1884")
    config = load_bridge_config(POC_SHARED)
    assert config.broker_host == "broker"
    assert config.broker_port == 1884


def test_only_host_set_keeps_the_file_port(no_broker_env, monkeypatch):
    monkeypatch.setenv("MQTT_HOST", "broker")
    config = load_bridge_config(POC_SHARED)
    assert (config.broker_host, config.broker_port) == ("broker", FILE_BROKER["port"])


def test_only_port_set_keeps_the_file_host(no_broker_env, monkeypatch):
    monkeypatch.setenv("MQTT_PORT", "2883")
    config = load_bridge_config(POC_SHARED)
    assert (config.broker_host, config.broker_port) == (FILE_BROKER["host"], 2883)


def test_empty_variables_count_as_not_set():
    assert broker_address({"host": "127.0.0.1", "port": 1883}, {"MQTT_HOST": " ", "MQTT_PORT": ""}) == ("127.0.0.1", 1883)


def test_the_compose_values_give_the_compose_broker():
    assert broker_address({"host": "127.0.0.1", "port": 1883}, {"MQTT_HOST": "broker", "MQTT_PORT": "1883"}) == ("broker", 1883)


@pytest.mark.parametrize("bad", ["abc", "0", "65536", "-1", "1883.5"])
def test_bad_env_port_stops_start_up_and_names_the_variable(bad):
    with pytest.raises(ValueError, match="MQTT_PORT"):
        broker_address({"host": "127.0.0.1", "port": 1883}, {"MQTT_PORT": bad})


@pytest.mark.parametrize("bad", [0, 70000, 1883.5, True, "x"])
def test_bad_file_port_stops_start_up_and_names_the_file(bad):
    with pytest.raises(ValueError, match="mqtt_topics.json"):
        broker_address({"host": "127.0.0.1", "port": bad}, {})


def test_empty_host_everywhere_stops_start_up():
    with pytest.raises(ValueError, match="MQTT_HOST"):
        broker_address({"host": "", "port": 1883}, {})


def test_compose_still_sets_mqtt_host_broker_for_the_amr_service():
    """The override is only useful if compose sets it; fail loudly if someone removes it."""
    import yaml

    compose = yaml.safe_load((POC_SHARED / "docker-compose.yml").read_text(encoding="utf-8"))
    env = compose["services"]["amr"]["environment"]
    assert "MQTT_HOST=broker" in env
