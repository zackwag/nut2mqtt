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


def test_per_ups_customization():
    options = {
        **MQTT,
        "upses": [
            {
                "friendly_name": "Living Room UPS",
                "name": "ups",
                "upscmd_username": "nut2mqtt",
                "upscmd_password": "secret",
                "driver_options": ["offdelay = 600", " ondelay = 660 "],
                "exclude": ["input.transfer.high", "beeper.enable"],
            },
            {"friendly_name": "Den UPS", "name": "denups", "host": "pi"},
        ],
        "sensors": [
            {
                "ups": "Living Room UPS",
                "key": "device.serial",
                "friendly_name": "Serial Number",
                "icon": "",
            },
            {"ups": "Living Room UPS", "key": "ups.load", "friendly_name": "Load Percent"},
        ],
    }
    files, _ = build_files(options, EXAMPLE)

    assert files["nut/ups.conf"].endswith("    offdelay = 600\n    ondelay = 660\n")
    bridge = validate_config(yaml.safe_load(files["bridges/living_room_ups.yaml"]))
    sensors = {s["key"]: s for s in bridge["sensors"]}
    assert sensors["device.serial"] == {
        "type": "sensor",
        "key": "device.serial",
        "friendly_name": "Serial Number",
    }
    assert sensors["ups.load"]["friendly_name"] == "Load Percent"
    assert sensors["ups.load"]["unit"] == "%"
    assert "input.transfer.high" not in sensors
    assert "beeper.enable" not in {c["key"] for c in bridge["commands"]}

    den = yaml.safe_load(files["bridges/den_ups.yaml"])
    assert den["sensors"] == EXAMPLE["sensors"]


def test_new_sensor_needs_friendly_name():
    ups = {"friendly_name": "UPS", "name": "ups"}
    sensors = [{"ups": "UPS", "key": "device.serial"}]
    with pytest.raises(ValueError, match="device.serial"):
        build_files({**MQTT, "upses": [ups], "sensors": sensors}, EXAMPLE)


def test_sensor_for_unknown_ups_rejected():
    ups = {"friendly_name": "UPS", "name": "ups"}
    sensors = [{"ups": "Garage UPS", "key": "device.serial", "friendly_name": "Serial"}]
    with pytest.raises(ValueError, match="Garage UPS"):
        build_files({**MQTT, "upses": [ups], "sensors": sensors}, EXAMPLE)
