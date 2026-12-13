"""Home Assistant app entry point.

Turns the app's options (/data/options.json) into NUT server config and one
bridge config per UPS, then hands off to the container entrypoint. The files
are regenerated on every start, so the options are the only source of truth.
"""

import json
import os
from pathlib import Path

import yaml

from nut2mqtt import sanitize_slug

OPTIONS_FILE = "/data/options.json"
OUT_DIR = Path("/tmp/nut2mqtt")
# Default sensors, commands and switches come from the example config.
EXAMPLE_CONFIG = "/app/config.yaml.example"
ENTRYPOINT = "/usr/local/bin/entrypoint.sh"


def merge_sensors(defaults, overrides):
    """Apply per-UPS sensor entries to the defaults: same key updates, new key adds."""
    sensors = {s["key"]: dict(s) for s in defaults}
    for override in overrides:
        fields = {k: v for k, v in override.items() if v not in (None, "")}
        key = fields["key"]
        if key not in sensors and not fields.get("friendly_name"):
            raise ValueError(f"Sensor {key!r} isn't a default, so it needs a friendly name")
        sensors[key] = {**sensors.get(key, {"type": "sensor"}), **fields}
    return list(sensors.values())


def build_files(options, example):
    """Return ({relative path: content}, run_nut_server) for the given options."""
    files = {}
    ups_conf = []
    users = {}
    # Top-level, not per UPS: Supervisor rejects a saved UPS entry missing a nested object list.
    custom = options.get("sensors", [])
    unknown = {s["ups"] for s in custom} - {u["friendly_name"] for u in options["upses"]}
    if unknown:
        raise ValueError(f"Sensors name UPSes that aren't configured: {sorted(unknown)}")
    for ups in options["upses"]:
        slug = sanitize_slug(ups["friendly_name"])
        host = ups.get("host")
        username = ups.get("upscmd_username")
        password = ups.get("upscmd_password")
        if f"bridges/{slug}.yaml" in files:
            raise ValueError(f"Two UPSes share the friendly name {ups['friendly_name']!r}")
        if not host:
            driver = ups.get("driver") or "usbhid-ups"
            extra = "".join(f"    {line.strip()}\n" for line in ups.get("driver_options", []))
            ups_conf.append(f"[{ups['name']}]\n    driver = {driver}\n    port = auto\n{extra}")
            if username:
                users[username] = password
        bridge = {
            "mqtt": {
                "broker": options["mqtt_broker"],
                "port": options["mqtt_port"],
                "username": options["mqtt_username"],
                "password": options["mqtt_password"],
                "client_id": f"nut2mqtt_{slug}",
                "base_topic": f"nut2mqtt/{slug}",
            },
            "ups": {
                "name": f"{ups['name']}@{host}" if host else ups["name"],
                "friendly_name": ups["friendly_name"],
            },
            "sensors": merge_sensors(
                example["sensors"],
                [
                    {k: v for k, v in s.items() if k != "ups"}
                    for s in custom
                    if s["ups"] == ups["friendly_name"]
                ],
            ),
        }
        if username:
            bridge["ups"]["upscmd_username"] = username
            bridge["ups"]["upscmd_password"] = password
            bridge["commands"] = example["commands"]
            bridge["switches"] = example["switches"]
        exclude = set(ups.get("exclude", []))
        for kind in ("sensors", "commands", "switches"):
            if kind in bridge:
                bridge[kind] = [e for e in bridge[kind] if e["key"] not in exclude]
        files[f"bridges/{slug}.yaml"] = yaml.safe_dump(bridge, sort_keys=False)

    run_nut_server = bool(ups_conf)
    if run_nut_server:
        files["nut/nut.conf"] = "MODE=netserver\n"
        files["nut/upsd.conf"] = "LISTEN 127.0.0.1 3493\n"
        files["nut/ups.conf"] = "".join(ups_conf)
        files["nut/upsd.users"] = "".join(
            f"[{name}]\n    password = {pw}\n    instcmds = ALL\n" for name, pw in users.items()
        )
    return files, run_nut_server


def main():
    with open(OPTIONS_FILE) as f:
        options = json.load(f)
    with open(EXAMPLE_CONFIG) as f:
        example = yaml.safe_load(f)
    files, run_nut_server = build_files(options, example)
    for rel, content in files.items():
        path = OUT_DIR / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    env = dict(
        os.environ,
        NUT2MQTT_CONFIG_DIR=str(OUT_DIR / "bridges"),
        NUT_CONFPATH=str(OUT_DIR / "nut"),
        RUN_NUT_SERVER="1" if run_nut_server else "0",
    )
    os.execve(ENTRYPOINT, [ENTRYPOINT], env)


if __name__ == "__main__":
    main()
