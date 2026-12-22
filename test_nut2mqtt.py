from typing import ClassVar
from unittest.mock import MagicMock, patch

import pytest

from nut2mqtt import (
    _identity_from_ups_data,
    build_binary_sensor_discovery,
    build_command_discovery,
    build_command_topic,
    build_discovery_topic,
    build_sensor_discovery,
    build_state_topic,
    build_switch_discovery,
    configure_tls,
    connect_mqtt,
    first_value,
    load_last_values,
    log_available_upscmds,
    make_entity_id,
    make_on_message,
    poll_loop,
    process_poll,
    read_ups,
    require_config,
    run_upscmd,
    sanitize_slug,
    save_last_values,
    switch_state_from_status,
    switch_state_on_values,
    validate_config,
)

# --- require_config ---


class TestRequireConfig:
    def test_single_key(self):
        assert require_config({"mqtt": "val"}, "mqtt") == "val"

    def test_nested_keys(self):
        cfg = {"mqtt": {"broker": "localhost"}}
        assert require_config(cfg, "mqtt", "broker") == "localhost"

    def test_missing_key_raises(self):
        with pytest.raises(KeyError, match="mqtt.broker"):
            require_config({"mqtt": {}}, "mqtt", "broker")

    def test_missing_top_level_raises(self):
        with pytest.raises(KeyError, match="mqtt"):
            require_config({}, "mqtt")

    def test_empty_value_raises(self):
        with pytest.raises(ValueError, match="must not be empty"):
            require_config({"mqtt": {"broker": ""}}, "mqtt", "broker")

    def test_none_value_raises(self):
        with pytest.raises(ValueError, match="must not be empty"):
            require_config({"key": None}, "key")

    def test_non_dict_intermediate_raises(self):
        with pytest.raises(KeyError):
            require_config({"mqtt": "string"}, "mqtt", "broker")


# --- validate_config ---


MINIMAL_CONFIG = {
    "mqtt": {"broker": "mqtt.local", "username": "u", "password": "p"},
    "ups": {"name": "ups1", "friendly_name": "My UPS"},
    "sensors": [{"key": "battery.charge", "friendly_name": "Battery"}],
}


class TestValidateConfig:
    def test_minimal_valid(self):
        result = validate_config(MINIMAL_CONFIG)
        assert result is MINIMAL_CONFIG

    def test_missing_mqtt_broker(self):
        cfg = {**MINIMAL_CONFIG, "mqtt": {"username": "u", "password": "p"}}
        with pytest.raises(KeyError, match="mqtt.broker"):
            validate_config(cfg)

    def test_missing_sensors(self):
        cfg = {**MINIMAL_CONFIG, "sensors": []}
        with pytest.raises(ValueError, match="No sensors"):
            validate_config(cfg)

    def test_commands_require_upscmd_credentials(self):
        cfg = {
            **MINIMAL_CONFIG,
            "commands": [{"key": "beeper.mute", "friendly_name": "Mute"}],
        }
        with pytest.raises(KeyError, match="upscmd_username"):
            validate_config(cfg)

    def test_commands_with_credentials(self):
        cfg = {
            **MINIMAL_CONFIG,
            "ups": {
                **MINIMAL_CONFIG["ups"],
                "upscmd_username": "u",
                "upscmd_password": "p",
            },
            "commands": [{"key": "beeper.mute", "friendly_name": "Mute"}],
        }
        assert validate_config(cfg) is cfg

    def test_switches_require_all_fields(self):
        cfg = {
            **MINIMAL_CONFIG,
            "ups": {
                **MINIMAL_CONFIG["ups"],
                "upscmd_username": "u",
                "upscmd_password": "p",
            },
            "switches": [{"key": "beeper", "friendly_name": "Beeper"}],
        }
        with pytest.raises(ValueError, match="missing required field"):
            validate_config(cfg)

    def test_switches_valid(self):
        cfg = {
            **MINIMAL_CONFIG,
            "ups": {
                **MINIMAL_CONFIG["ups"],
                "upscmd_username": "u",
                "upscmd_password": "p",
            },
            "switches": [
                {
                    "key": "beeper",
                    "friendly_name": "Beeper",
                    "status_key": "ups.beeper.status",
                    "command_on": "beeper.enable",
                    "command_off": "beeper.disable",
                }
            ],
        }
        assert validate_config(cfg) is cfg

    def test_missing_username_without_client_cert(self):
        cfg = {**MINIMAL_CONFIG, "mqtt": {"broker": "mqtt.local"}}
        with pytest.raises(KeyError, match="mqtt.username"):
            validate_config(cfg)

    def test_client_cert_makes_username_optional(self):
        cfg = {
            **MINIMAL_CONFIG,
            "mqtt": {
                "broker": "mqtt.local",
                "ca_cert": "certs/ca.crt",
                "client_cert": "certs/client.crt",
                "client_key": "certs/client.key",
            },
        }
        assert validate_config(cfg) is cfg

    def test_client_cert_with_username_still_needs_password(self):
        cfg = {
            **MINIMAL_CONFIG,
            "mqtt": {
                "broker": "mqtt.local",
                "username": "u",
                "client_cert": "certs/client.crt",
                "client_key": "certs/client.key",
            },
        }
        with pytest.raises(KeyError, match="mqtt.password"):
            validate_config(cfg)

    def test_client_cert_with_password_still_needs_username(self):
        cfg = {
            **MINIMAL_CONFIG,
            "mqtt": {
                "broker": "mqtt.local",
                "password": "p",
                "client_cert": "certs/client.crt",
                "client_key": "certs/client.key",
            },
        }
        with pytest.raises(KeyError, match="mqtt.username"):
            validate_config(cfg)

    def test_tls_false_with_cert_files_is_rejected(self):
        cfg = {
            **MINIMAL_CONFIG,
            "mqtt": {**MINIMAL_CONFIG["mqtt"], "tls": False, "ca_cert": "certs/ca.crt"},
        }
        with pytest.raises(ValueError, match="'mqtt.tls' is false but ca_cert"):
            validate_config(cfg)

    def test_tls_false_alone_is_fine(self):
        cfg = {**MINIMAL_CONFIG, "mqtt": {**MINIMAL_CONFIG["mqtt"], "tls": False}}
        assert validate_config(cfg) is cfg

    def test_quoted_tls_is_rejected(self):
        cfg = {**MINIMAL_CONFIG, "mqtt": {**MINIMAL_CONFIG["mqtt"], "tls": "false"}}
        with pytest.raises(ValueError, match="must be true or false"):
            validate_config(cfg)

    @pytest.mark.parametrize("only", ["client_cert", "client_key"])
    def test_client_cert_and_key_must_be_set_together(self, only):
        cfg = {
            **MINIMAL_CONFIG,
            "mqtt": {**MINIMAL_CONFIG["mqtt"], only: "certs/client.pem"},
        }
        with pytest.raises(ValueError, match="must be set together"):
            validate_config(cfg)


# --- configure_tls ---


class TestConfigureTls:
    def test_off_by_default(self):
        client = MagicMock()
        assert configure_tls(client, MINIMAL_CONFIG["mqtt"]) is False
        client.tls_set.assert_not_called()

    def test_tls_flag_uses_system_trust_store(self):
        client = MagicMock()
        assert configure_tls(client, {"tls": True}) is True
        client.tls_set.assert_called_once_with(ca_certs=None, certfile=None, keyfile=None)

    def test_ca_cert_alone_enables_tls(self):
        client = MagicMock()
        assert configure_tls(client, {"ca_cert": "certs/ca.crt"}) is True
        client.tls_set.assert_called_once_with(ca_certs="certs/ca.crt", certfile=None, keyfile=None)

    def test_client_certificate(self):
        client = MagicMock()
        conf = {
            "ca_cert": "certs/ca.crt",
            "client_cert": "certs/client.crt",
            "client_key": "certs/client.key",
        }
        assert configure_tls(client, conf) is True
        client.tls_set.assert_called_once_with(
            ca_certs="certs/ca.crt",
            certfile="certs/client.crt",
            keyfile="certs/client.key",
        )


# --- connect_mqtt ---


class TestConnectMqtt:
    @patch("nut2mqtt.mqtt.Client")
    def test_cert_only_login_skips_username(self, mock_client_cls):
        conf = {
            "broker": "mqtt.local",
            "port": 8883,
            "client_cert": "certs/client.crt",
            "client_key": "certs/client.key",
        }
        client = connect_mqtt(conf, "avail")
        client.username_pw_set.assert_not_called()
        client.tls_set.assert_called_once()
        client.connect.assert_called_once_with("mqtt.local", 8883, 60)

    @patch("nut2mqtt.mqtt.Client")
    def test_username_login(self, mock_client_cls):
        conf = {**MINIMAL_CONFIG["mqtt"], "port": 1883}
        client = connect_mqtt(conf, "avail")
        client.username_pw_set.assert_called_once_with(conf["username"], conf["password"])
        client.tls_set.assert_not_called()

    @patch("nut2mqtt.mqtt.Client")
    def test_bad_cert_exits_cleanly(self, mock_client_cls):
        mock_client_cls.return_value.tls_set.side_effect = FileNotFoundError("certs/ca.crt")
        conf = {"broker": "mqtt.local", "port": 8883, "ca_cert": "certs/ca.crt"}
        with pytest.raises(SystemExit):
            connect_mqtt(conf, "avail")
        mock_client_cls.return_value.connect.assert_not_called()


# --- sanitize_slug ---


class TestSanitizeSlug:
    def test_simple(self):
        assert sanitize_slug("hello") == "hello"

    def test_uppercase(self):
        assert sanitize_slug("My UPS") == "my_ups"

    def test_special_chars(self):
        assert sanitize_slug("ups-1.local") == "ups_1_local"

    def test_leading_trailing_spaces(self):
        assert sanitize_slug("  test  ") == "test"

    def test_preserves_underscores(self):
        assert sanitize_slug("battery_charge") == "battery_charge"


# --- first_value ---


class TestFirstValue:
    def test_returns_first_found(self):
        data = {"a": 1, "b": 2}
        assert first_value(data, "a", "b") == 1

    def test_skips_missing(self):
        data = {"b": 2}
        assert first_value(data, "a", "b") == 2

    def test_returns_default_when_all_missing(self):
        assert first_value({}, "a", "b", default="fallback") == "fallback"

    def test_default_is_none(self):
        assert first_value({}, "a") is None

    def test_returns_falsy_value(self):
        assert first_value({"a": 0}, "a") == 0

    def test_skips_none_values(self):
        data = {"a": None, "b": "real"}
        assert first_value(data, "a", "b") == "real"


# --- topic builders ---


class TestTopicBuilders:
    def test_discovery_topic_default(self):
        assert build_discovery_topic("my_sensor") == "homeassistant/sensor/my_sensor/config"

    def test_discovery_topic_binary(self):
        assert (
            build_discovery_topic("my_bin", "binary_sensor")
            == "homeassistant/binary_sensor/my_bin/config"
        )

    def test_discovery_topic_button(self):
        assert build_discovery_topic("my_btn", "button") == "homeassistant/button/my_btn/config"

    def test_state_topic(self):
        assert build_state_topic("nut2mqtt", "ups_battery") == "nut2mqtt/ups_battery/state"

    def test_command_topic(self):
        assert build_command_topic("nut2mqtt", "ups_beeper") == "nut2mqtt/ups_beeper/set"


# --- make_entity_id ---


class TestMakeEntityId:
    def test_basic(self):
        assert make_entity_id("My UPS", "battery.charge") == "my_ups_battery_charge"

    def test_deduplicates_prefix(self):
        assert make_entity_id("My UPS", "my_ups_battery") == "my_ups_battery"

    def test_special_chars(self):
        assert make_entity_id("UPS-1", "ups.status") == "ups_1_ups_status"


# --- switch_state_on_values ---


class TestSwitchStateOnValues:
    def test_default(self):
        assert switch_state_on_values({}) == {"enabled"}

    def test_custom_list(self):
        assert switch_state_on_values({"state_on": ["enabled", "muted"]}) == {
            "enabled",
            "muted",
        }

    def test_string_value(self):
        assert switch_state_on_values({"state_on": "on"}) == {"on"}

    def test_lowercased(self):
        assert switch_state_on_values({"state_on": ["ENABLED"]}) == {"enabled"}


# --- switch_state_from_status ---


class TestSwitchStateFromStatus:
    def test_on(self):
        assert switch_state_from_status("enabled", {"enabled"}) == "ON"

    def test_off(self):
        assert switch_state_from_status("disabled", {"enabled"}) == "OFF"

    def test_case_insensitive(self):
        assert switch_state_from_status("ENABLED", {"enabled"}) == "ON"

    def test_strips_whitespace(self):
        assert switch_state_from_status("  enabled  ", {"enabled"}) == "ON"

    def test_muted_counts_as_on(self):
        assert switch_state_from_status("muted", {"enabled", "muted"}) == "ON"


# --- Shared fixtures for discovery tests ---


DEVICE_INFO = {
    "identifiers": ["my_ups"],
    "name": "My UPS",
    "manufacturer": "CyberPower",
    "model": "CP1500",
    "sw_version": "2.8.0",
}
BASE_TOPIC = "nut2mqtt"
AVAIL_TOPIC = "nut2mqtt/my_ups_sensors/availability"


# --- build_sensor_discovery ---


class TestBuildSensorDiscovery:
    def test_basic_sensor(self):
        sensor = {
            "key": "battery.charge",
            "friendly_name": "Battery Charge",
            "unit": "%",
            "icon": "mdi:battery",
            "device_class": "battery",
        }
        payload, entity_id = build_sensor_discovery(sensor, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC)
        assert entity_id == "my_ups_battery_charge"
        assert payload["name"] == "My UPS Battery Charge"
        assert payload["unique_id"] == "my_ups_battery_charge"
        assert payload["state_topic"] == "nut2mqtt/my_ups_battery_charge/state"
        assert payload["unit_of_measurement"] == "%"
        assert payload["icon"] == "mdi:battery"
        assert payload["device_class"] == "battery"
        assert payload["device"] is DEVICE_INFO
        assert payload["availability_topic"] == AVAIL_TOPIC

    def test_entity_category(self):
        sensor = {
            "key": "battery.runtime",
            "friendly_name": "Runtime",
            "entity_category": "diagnostic",
        }
        payload, _ = build_sensor_discovery(sensor, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC)
        assert payload["entity_category"] == "diagnostic"

    def test_state_class(self):
        sensor = {
            "key": "ups.load",
            "friendly_name": "Load",
            "unit": "%",
            "state_class": "measurement",
        }
        payload, _ = build_sensor_discovery(sensor, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC)
        assert payload["state_class"] == "measurement"

    def test_no_optional_fields(self):
        sensor = {"key": "ups.status", "friendly_name": "Status"}
        payload, _ = build_sensor_discovery(sensor, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC)
        assert "unit_of_measurement" not in payload
        assert "icon" not in payload
        assert "device_class" not in payload
        assert "state_class" not in payload

    def test_strips_device_name_prefix(self):
        sensor = {"key": "ups.load", "friendly_name": "My UPS Load"}
        payload, _ = build_sensor_discovery(sensor, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC)
        assert payload["name"] == "My UPS Load"

    def test_returns_none_for_missing_key(self):
        assert build_sensor_discovery({}, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC) is None
        assert build_sensor_discovery({"key": ""}, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC) is None


# --- build_binary_sensor_discovery ---


class TestBuildBinarySensorDiscovery:
    def test_basic(self):
        payload, entity_id = build_binary_sensor_discovery(
            "my_ups", "My UPS", "nut2mqtt/my_ups_connected/availability", DEVICE_INFO
        )
        assert entity_id == "my_ups_connected"
        assert payload["name"] == "My UPS Connected"
        assert payload["device_class"] == "connectivity"
        assert payload["payload_on"] == "online"
        assert payload["payload_off"] == "offline"
        assert payload["unique_id"] == "my_ups_connected"


# --- build_command_discovery ---


class TestBuildCommandDiscovery:
    def test_basic_command(self):
        command = {
            "key": "beeper.mute",
            "friendly_name": "Mute Beeper",
            "icon": "mdi:volume-mute",
            "entity_category": "config",
        }
        payload, entity_id = build_command_discovery(command, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC)
        assert entity_id == "my_ups_beeper_mute"
        assert payload["name"] == "My UPS Mute Beeper"
        assert payload["command_topic"] == "nut2mqtt/my_ups_beeper_mute/set"
        assert payload["payload_press"] == "PRESS"
        assert payload["icon"] == "mdi:volume-mute"
        assert payload["entity_category"] == "config"

    def test_returns_none_for_missing_key(self):
        assert build_command_discovery({}, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC) is None

    def test_no_optional_fields(self):
        command = {"key": "test.battery", "friendly_name": "Test"}
        payload, _ = build_command_discovery(command, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC)
        assert "icon" not in payload
        assert "entity_category" not in payload


# --- build_switch_discovery ---


class TestBuildSwitchDiscovery:
    SWITCH: ClassVar = {
        "key": "beeper",
        "friendly_name": "Beeper",
        "status_key": "ups.beeper.status",
        "command_on": "beeper.enable",
        "command_off": "beeper.disable",
        "icon": "mdi:bell",
        "entity_category": "config",
    }

    def test_basic_switch(self):
        payload, entity_id = build_switch_discovery(
            self.SWITCH, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC
        )
        assert entity_id == "my_ups_beeper"
        assert payload["name"] == "My UPS Beeper"
        assert payload["state_topic"] == "nut2mqtt/my_ups_beeper/state"
        assert payload["command_topic"] == "nut2mqtt/my_ups_beeper/set"
        assert payload["payload_on"] == "ON"
        assert payload["payload_off"] == "OFF"
        assert payload["optimistic"] is False
        assert payload["icon"] == "mdi:bell"

    def test_optimistic(self):
        switch = {**self.SWITCH, "optimistic": True}
        payload, _ = build_switch_discovery(switch, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC)
        assert payload["optimistic"] is True

    def test_returns_none_missing_key(self):
        assert build_switch_discovery({}, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC) is None

    def test_returns_none_missing_status_key(self):
        switch = {"key": "beeper", "command_on": "on", "command_off": "off"}
        assert build_switch_discovery(switch, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC) is None

    def test_returns_none_missing_commands(self):
        switch = {"key": "beeper", "status_key": "ups.beeper.status"}
        assert build_switch_discovery(switch, DEVICE_INFO, BASE_TOPIC, AVAIL_TOPIC) is None


# --- _identity_from_ups_data ---


class TestIdentityFromUpsData:
    def test_full_data(self):
        data = {
            "device.mfr": "CyberPower",
            "device.model": "CP1500",
            "driver.version": "2.8.0",
            "driver.version.data": "HID 0.47",
        }
        result = _identity_from_ups_data(data)
        assert result["manufacturer"] == "CyberPower"
        assert result["model"] == "CP1500"
        assert result["sw_version"] == "2.8.0 (HID 0.47)"

    def test_ups_fallback_fields(self):
        data = {"ups.mfr": "APC", "ups.model": "Back-UPS"}
        result = _identity_from_ups_data(data)
        assert result["manufacturer"] == "APC"
        assert result["model"] == "Back-UPS"

    def test_driver_version_only(self):
        data = {"driver.version": "2.8.0"}
        result = _identity_from_ups_data(data)
        assert result["sw_version"] == "2.8.0"

    def test_empty_data(self):
        result = _identity_from_ups_data({})
        assert result["manufacturer"] is None
        assert result["model"] is None
        assert result["sw_version"] is None


# --- read_ups (mocked subprocess) ---


class TestReadUps:
    @patch("nut2mqtt.subprocess.run")
    def test_parses_output(self, mock_run):
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout="battery.charge: 100\nups.status: OL\ninput.voltage: 120.3\n",
        )
        result = read_ups("myups")
        assert result["battery.charge"] == "100"
        assert result["ups.status"] == "OL"
        assert result["input.voltage"] == "120.3"

    @patch("nut2mqtt.subprocess.run")
    def test_handles_colon_in_value(self, mock_run):
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout="ups.id: my:ups:name\n",
        )
        result = read_ups("myups")
        assert result["ups.id"] == "my:ups:name"

    @patch("nut2mqtt.subprocess.run")
    def test_returns_empty_on_failure(self, mock_run):
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="Error: timeout\n")
        with patch("nut2mqtt.log_warning") as mock_warning:
            assert read_ups("myups") == {}
        assert "Error: timeout" in mock_warning.call_args[0][0]

    @patch("nut2mqtt.subprocess.run", side_effect=Exception("not found"))
    def test_returns_empty_on_exception(self, mock_run):
        assert read_ups("myups") == {}

    @patch("nut2mqtt.subprocess.run")
    def test_uses_default_upsc_path(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="")
        read_ups("myups")
        assert mock_run.call_args[0][0][0] == "upsc"

    @patch("nut2mqtt.subprocess.run")
    def test_uses_configured_upsc_path(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="")
        read_ups("myups", "/opt/nut/bin/upsc")
        assert mock_run.call_args[0][0][0] == "/opt/nut/bin/upsc"


# --- NUT client timeouts (real subprocess) ---


class TestNutTimeout:
    @pytest.fixture
    def hanging_client(self, tmp_path):
        script = tmp_path / "hang"
        script.write_text("#!/bin/sh\nexec sleep 5\n")
        script.chmod(0o755)
        with patch("nut2mqtt.NUT_TIMEOUT", 0.2):
            yield str(script)

    def test_read_ups_gives_up(self, hanging_client):
        assert read_ups("myups", hanging_client) == {}

    def test_upscmd_gives_up_without_logging_password(self, hanging_client):
        with patch("nut2mqtt.log_error") as mock_error:
            assert run_upscmd("myups", "test.cmd", "u", "s3cret", hanging_client) is False
        message = mock_error.call_args[0][0]
        assert "timed out" in message
        assert "s3cret" not in message

    def test_listing_commands_gives_up(self, hanging_client):
        with patch("nut2mqtt.log_error") as mock_error:
            log_available_upscmds("myups", hanging_client)
        assert "timed out" in mock_error.call_args[0][0]


# --- poll retries ---


class _StopPolling(BaseException):
    """Breaks out of poll_loop's infinite loop."""


class TestPollRetry:
    def _availability(self, reads):
        """Run one poll_loop iteration; return what it published to the sensor availability topic."""
        client = MagicMock()

        def fake_sleep(seconds):
            if seconds == 30:
                raise _StopPolling

        with (
            patch("nut2mqtt.read_ups", side_effect=reads) as mock_read,
            patch("nut2mqtt.time.sleep", side_effect=fake_sleep),
            patch("nut2mqtt.save_last_values"),
            pytest.raises(_StopPolling),
        ):
            poll_loop(client, "myups", {}, {}, {}, "sensors/avail", "connected/avail", 30)
        published = [c[0][1] for c in client.publish.call_args_list if c[0][0] == "sensors/avail"]
        return published, mock_read.call_count

    def test_failed_read_is_retried_before_marking_offline(self):
        assert self._availability([{}, {}, {"ups.status": "OL"}]) == (["online"], 3)

    def test_marks_offline_after_all_attempts_fail(self):
        assert self._availability([{}, {}, {}]) == (["offline"], 3)

    @patch("nut2mqtt.run_upscmd", return_value=True)
    @patch("nut2mqtt.read_ups", return_value={})
    def test_failed_read_after_command_does_not_mark_offline(self, mock_read, mock_cmd):
        client = MagicMock()
        on_message = make_on_message(
            "myups", {"cmd": "beeper.toggle"}, {}, "u", "p", {}, {}, {}, "s", "b", 0
        )
        on_message(client, None, MagicMock(topic="cmd"))
        mock_read.assert_called_once()
        client.publish.assert_not_called()


# --- run_upscmd (mocked subprocess) ---


class TestRunUpscmd:
    @patch("nut2mqtt.subprocess.run")
    def test_success(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0)
        assert run_upscmd("myups", "beeper.mute", "admin", "pass") is True

    @patch("nut2mqtt.subprocess.run")
    def test_failure(self, mock_run):
        mock_run.return_value = MagicMock(returncode=1, stderr="access denied")
        assert run_upscmd("myups", "beeper.mute", "admin", "pass") is False

    @patch("nut2mqtt.subprocess.run", side_effect=Exception("boom"))
    def test_exception(self, mock_run):
        assert run_upscmd("myups", "beeper.mute", "admin", "pass") is False

    @patch("nut2mqtt.subprocess.run")
    def test_uses_default_upscmd_path(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0)
        run_upscmd("myups", "beeper.mute", "admin", "pass")
        assert mock_run.call_args[0][0][0] == "upscmd"

    @patch("nut2mqtt.subprocess.run")
    def test_uses_configured_upscmd_path(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0)
        run_upscmd("myups", "beeper.mute", "admin", "pass", "/opt/nut/bin/upscmd")
        assert mock_run.call_args[0][0][0] == "/opt/nut/bin/upscmd"


# --- Persistence ---


class TestPersistence:
    def test_save_and_load(self, tmp_path, monkeypatch):
        path = str(tmp_path / "last.json")
        monkeypatch.setattr("nut2mqtt.LAST_VALUES_FILE", path)
        save_last_values({"sensor_a": "42"})
        result = load_last_values()
        assert result == {"sensor_a": "42"}

    def test_load_missing_file(self, tmp_path, monkeypatch):
        monkeypatch.setattr("nut2mqtt.LAST_VALUES_FILE", str(tmp_path / "nope.json"))
        assert load_last_values() == {}

    def test_load_corrupt_json(self, tmp_path, monkeypatch):
        path = tmp_path / "bad.json"
        path.write_text("not json{{{")
        monkeypatch.setattr("nut2mqtt.LAST_VALUES_FILE", str(path))
        assert load_last_values() == {}


# --- process_poll ---


class TestProcessPoll:
    def _make_sensor_lookup(self):
        return {
            "my_ups_battery_charge": {
                "key": "battery.charge",
                "state_topic": "nut2mqtt/my_ups_battery_charge/state",
                "beeper": False,
            },
            "my_ups_ups_status": {
                "key": "ups.status",
                "state_topic": "nut2mqtt/my_ups_ups_status/state",
                "beeper": False,
            },
            "my_ups_beeper_status": {
                "key": "ups.beeper.status",
                "state_topic": "nut2mqtt/my_ups_beeper_status/state",
                "beeper": True,
            },
        }

    def test_publishes_changed_values(self):
        client = MagicMock()
        last_values = {}
        ups_data = {"battery.charge": "100", "ups.status": "OL"}

        process_poll(
            client,
            ups_data,
            self._make_sensor_lookup(),
            {},
            last_values,
            AVAIL_TOPIC,
            "nut2mqtt/bin/avail",
        )

        published_topics = [c[0][0] for c in client.publish.call_args_list]
        assert "nut2mqtt/my_ups_battery_charge/state" in published_topics
        assert last_values["my_ups_battery_charge"] == "100"

    def test_skips_unchanged_values(self):
        client = MagicMock()
        last_values = {"my_ups_battery_charge": "100"}
        ups_data = {"battery.charge": "100"}

        process_poll(
            client,
            ups_data,
            self._make_sensor_lookup(),
            {},
            last_values,
            AVAIL_TOPIC,
            "nut2mqtt/bin/avail",
        )

        state_publishes = [
            c
            for c in client.publish.call_args_list
            if c[0][0] == "nut2mqtt/my_ups_battery_charge/state"
        ]
        assert len(state_publishes) == 0

    def test_marks_offline_when_no_data(self):
        client = MagicMock()
        last_values = {"my_ups_battery_charge": "100"}

        process_poll(
            client,
            {},
            self._make_sensor_lookup(),
            {},
            last_values,
            AVAIL_TOPIC,
            "nut2mqtt/bin/avail",
        )

        offline_calls = [c for c in client.publish.call_args_list if c[0][1] == "offline"]
        assert len(offline_calls) == 2
        assert last_values == {}

    def test_beeper_title_cased(self):
        client = MagicMock()
        last_values = {}
        ups_data = {"ups.beeper.status": "enabled"}

        process_poll(
            client,
            ups_data,
            self._make_sensor_lookup(),
            {},
            last_values,
            AVAIL_TOPIC,
            "nut2mqtt/bin/avail",
        )

        assert last_values["my_ups_beeper_status"] == "Enabled"

    def test_prunes_stale_sensors(self):
        client = MagicMock()
        last_values = {"my_ups_battery_charge": "100", "my_ups_stale_sensor": "old"}
        ups_data = {"battery.charge": "100"}

        process_poll(
            client,
            ups_data,
            self._make_sensor_lookup(),
            {},
            last_values,
            AVAIL_TOPIC,
            "nut2mqtt/bin/avail",
        )

        assert "my_ups_stale_sensor" not in last_values

    @patch("nut2mqtt.save_last_values")
    def test_publishes_switch_state(self, mock_save):
        client = MagicMock()
        last_values = {}
        ups_data = {"ups.beeper.status": "enabled"}
        switch_lookup = {
            "my_ups_beeper": {
                "status_key": "ups.beeper.status",
                "state_topic": "nut2mqtt/my_ups_beeper/state",
                "state_on": {"enabled", "muted"},
            },
        }

        process_poll(
            client,
            ups_data,
            {},
            switch_lookup,
            last_values,
            AVAIL_TOPIC,
            "nut2mqtt/bin/avail",
        )

        switch_publishes = [
            c for c in client.publish.call_args_list if c[0][0] == "nut2mqtt/my_ups_beeper/state"
        ]
        assert len(switch_publishes) == 1
        assert switch_publishes[0][0][1] == "ON"
        assert last_values["my_ups_beeper"] == "ON"
