# Changelog

## [1.15.2](https://github.com/zackwag/nut2mqtt/compare/v1.15.1...v1.15.2) (2026-12-23)


### Miscellaneous Chores

* **deps:** update pyyaml requirement from &gt;=6.0.4 to &gt;=6.0.5 ([#65](https://github.com/zackwag/nut2mqtt/issues/65)) ([3085087](https://github.com/zackwag/nut2mqtt/commit/3085087ba34723a91fc9eff31ec9a5adf4a380dd))

## [1.15.1](https://github.com/zackwag/nut2mqtt/compare/v1.15.0...v1.15.1) (2026-12-22)


### Bug Fixes

* retry failed polls before marking the UPS offline ([#63](https://github.com/zackwag/nut2mqtt/issues/63)) ([bfb4d9f](https://github.com/zackwag/nut2mqtt/commit/bfb4d9f980d4603afc92e0e8cae70b9032a47db7))

## [1.15.0](https://github.com/zackwag/nut2mqtt/compare/v1.14.0...v1.15.0) (2026-12-13)


### Features

* per-UPS sensors, exclusions and driver options in the Home Assistant app ([#62](https://github.com/zackwag/nut2mqtt/issues/62)) ([039c681](https://github.com/zackwag/nut2mqtt/commit/039c681531498deda3d38688295a1e87f1d1fd72))


### Bug Fixes

* start upsd directly so NUT_CONFPATH's nut.conf is honored ([#60](https://github.com/zackwag/nut2mqtt/issues/60)) ([003c782](https://github.com/zackwag/nut2mqtt/commit/003c782f522c5773b0287ed508e81d760ead4a6e))

## [1.14.0](https://github.com/zackwag/nut2mqtt/compare/v1.13.0...v1.14.0) (2026-12-13)


### Features

* generate config from Home Assistant app options ([#58](https://github.com/zackwag/nut2mqtt/issues/58)) ([8832a92](https://github.com/zackwag/nut2mqtt/commit/8832a92a3d84a91b0dc86a0b21a8d8642624da9d))

## [1.13.0](https://github.com/zackwag/nut2mqtt/compare/v1.12.1...v1.13.0) (2026-12-12)


### Features

* run one bridge per config file with NUT2MQTT_CONFIG_DIR ([#56](https://github.com/zackwag/nut2mqtt/issues/56)) ([347b0ae](https://github.com/zackwag/nut2mqtt/commit/347b0aec869ebd2b83b71056fe4879db75bfb34b))

## [1.12.1](https://github.com/zackwag/nut2mqtt/compare/v1.12.0...v1.12.1) (2026-11-29)


### Bug Fixes

* fall back to port 1883 when mqtt.port is left blank ([#53](https://github.com/zackwag/nut2mqtt/issues/53)) ([66780c3](https://github.com/zackwag/nut2mqtt/commit/66780c303795bed54efa1ff5ad7c4064a511c36e))

## [1.12.0](https://github.com/zackwag/nut2mqtt/compare/v1.11.5...v1.12.0) (2026-11-29)


### Features

* TLS and client certificate options for the MQTT connection ([#50](https://github.com/zackwag/nut2mqtt/issues/50)) ([2afca11](https://github.com/zackwag/nut2mqtt/commit/2afca11dcfe8c6a698b2baf322b3131fd5f2e2d3))


### Bug Fixes

* default mqtt.port to 1883 as documented ([#51](https://github.com/zackwag/nut2mqtt/issues/51)) ([36fc3c3](https://github.com/zackwag/nut2mqtt/commit/36fc3c38180fd1c1c888d86081508d3e33d46e18))

## [1.11.5](https://github.com/zackwag/nut2mqtt/compare/v1.11.4...v1.11.5) (2026-11-25)


### Miscellaneous Chores

* **deps:** update pyyaml requirement from &gt;=6.0.3 to &gt;=6.0.4 ([#48](https://github.com/zackwag/nut2mqtt/issues/48)) ([3be5a78](https://github.com/zackwag/nut2mqtt/commit/3be5a78f860fc598f200b6f1700475478037e1b7))

## [1.11.4](https://github.com/zackwag/nut2mqtt/compare/v1.11.3...v1.11.4) (2026-11-11)


### Miscellaneous Chores

* fix dependabot commit-message prefixes for conventional commits ([#46](https://github.com/zackwag/nut2mqtt/issues/46)) ([6186ed6](https://github.com/zackwag/nut2mqtt/commit/6186ed6391eeea6cad60588869e2a02110244a31))

## [1.11.3](https://github.com/zackwag/nut2mqtt/compare/v1.11.2...v1.11.3) (2026-11-11)


### Miscellaneous Chores

* **deps:** bump python from 3.14-slim to 3.15-slim ([#43](https://github.com/zackwag/nut2mqtt/issues/43)) ([4e2e382](https://github.com/zackwag/nut2mqtt/commit/4e2e382f9467214971d1dc31e51992190ffc29b4))
* **deps:** update paho-mqtt requirement from &gt;=2.1.0 to &gt;=2.2.0 ([#44](https://github.com/zackwag/nut2mqtt/issues/44)) ([368def0](https://github.com/zackwag/nut2mqtt/commit/368def0e3e8b0d1685827ddfb208717eb3d3257e))

## [1.11.2](https://github.com/zackwag/nut2mqtt/compare/v1.11.1...v1.11.2) (2026-11-04)


### Bug Fixes

* pass state_class through sensor discovery ([#41](https://github.com/zackwag/nut2mqtt/issues/41)) ([a08455b](https://github.com/zackwag/nut2mqtt/commit/a08455b6075e89c5e2f618d8af5a5a8cc9039408))

## [1.11.1](https://github.com/zackwag/nut2mqtt/compare/v1.11.0...v1.11.1) (2026-09-29)


### Documentation

* add CLAUDE.md and fix minimum Python version in README ([#38](https://github.com/zackwag/nut2mqtt/issues/38)) ([e5b7dd9](https://github.com/zackwag/nut2mqtt/commit/e5b7dd957af3a79dd9d9c08c35de3617939ff39f))

## [1.11.0](https://github.com/zackwag/nut2mqtt/compare/v1.10.1...v1.11.0) (2026-09-17)


### Features

* **ci:** add ruff lint + format check ([#33](https://github.com/zackwag/nut2mqtt/issues/33)) ([0f3d04b](https://github.com/zackwag/nut2mqtt/commit/0f3d04b5bb1e6d4b5ed2f1517d4cdb15b659eeab))

## [1.10.1](https://github.com/zackwag/nut2mqtt/compare/v1.10.0...v1.10.1) (2026-09-17)


### Bug Fixes

* **ci:** use RELEASE_PLEASE_TOKEN so releases trigger downstream workflows ([#31](https://github.com/zackwag/nut2mqtt/issues/31)) ([92a146d](https://github.com/zackwag/nut2mqtt/commit/92a146d57611930dcabac1eaf0527e8957d985fd))

## [1.10.0](https://github.com/zackwag/nut2mqtt/compare/v1.9.0...v1.10.0) (2026-09-17)


### Features

* **ci:** adopt release-please ([#27](https://github.com/zackwag/nut2mqtt/issues/27)) ([fd36a46](https://github.com/zackwag/nut2mqtt/commit/fd36a46b183cc1c67575e701b094b542799f4e8a))


### Bug Fixes

* **ci:** mark the version line so release-please updates it ([#30](https://github.com/zackwag/nut2mqtt/issues/30)) ([6ed698c](https://github.com/zackwag/nut2mqtt/commit/6ed698ca27bf1798eed8e9b52d6a00b7ad3b636b))


### Documentation

* add CONTRIBUTING and AGENTS guides ([#26](https://github.com/zackwag/nut2mqtt/issues/26)) ([99b09c2](https://github.com/zackwag/nut2mqtt/commit/99b09c287250e2e078003c9dcc1c1004cf8e37f4))
