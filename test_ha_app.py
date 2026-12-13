from pathlib import Path

import pytest
import yaml

from ha_app import build_files
from nut2mqtt import validate_config

EXAMPLE = yaml.safe_load(Path(__file__).with_name("config.yaml.example").read_text())
MQTT = {
    "mqtt_broker": "core-mosquitto",
    "mqtt_port": 1883,
    "mqtt_username": "user",
    "mqtt_password": "pass",
}


def test_local_and_remote_ups():
    options = {
        **MQTT,
        "upses": [
            {
                "friendly_name": "Den UPS",
                "name": "ups",
                "upscmd_username": "nut2mqtt",
                "upscmd_password": "secret",
            },
            {"friendly_name": "Office UPS", "name": "ups", "host": "192.168.1.20"},
        ],
    }
    files, run_nut_server = build_files(options, EXAMPLE)

    assert run_nut_server
    assert files["nut/ups.conf"] == "[ups]\n    driver = usbhid-ups\n    port = auto\n"
    assert "[nut2mqtt]\n    password = secret\n" in files["nut/upsd.users"]

    den = validate_config(yaml.safe_load(files["bridges/den_ups.yaml"]))
    assert den["ups"]["name"] == "ups"
    assert den["mqtt"]["client_id"] == "nut2mqtt_den_ups"
    assert den["commands"] and den["switches"]

    office = validate_config(yaml.safe_load(files["bridges/office_ups.yaml"]))
    assert office["ups"]["name"] == "ups@192.168.1.20"
    assert office["mqtt"]["base_topic"] == "nut2mqtt/office_ups"
    assert "commands" not in office and "switches" not in office


def test_remote_only_skips_nut_server():
    options = {**MQTT, "upses": [{"friendly_name": "Pi", "name": "ups", "host": "pi"}]}
    files, run_nut_server = build_files(options, EXAMPLE)
    assert not run_nut_server
    assert list(files) == ["bridges/pi.yaml"]


def test_duplicate_friendly_names_rejected():
    ups = {"friendly_name": "UPS", "name": "ups"}
    with pytest.raises(ValueError):
        build_files({**MQTT, "upses": [ups, ups]}, EXAMPLE)
