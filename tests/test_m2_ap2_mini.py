"""The AP2 Mini on an M2, read from the laser's own list.

An M2 on firmware 40.141.015 lists the AP2 Mini as accessory 85, with its
own ``M9400`` report as ``common_status`` (serial redacted); the same
report arrives as the ``/v1/project/accessory/message`` push when it
changes. The reports below are the ones it sent while it was switched on
the device. Nothing is passed to it.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

from homeassistant.components.update import UpdateEntity
from homeassistant.core import HomeAssistant

from custom_components.xtool.protocols import DEVICE_MODELS
from custom_components.xtool.protocols.accessories import ACCESSORY_DEFINITIONS
from custom_components.xtool.protocols.accessories.entities import build_accessory_entities
from custom_components.xtool.protocols.base import XtoolDeviceState
from custom_components.xtool.protocols.ws_v2.protocol_m2 import M2WSV2Protocol

from .conftest import build_coordinator

SERIAL = "MXAS000000000000H00000D"
HEAD = f'A40.226.003.552A.01.B01 N"{SERIAL}"'
KEY = f"MiniPurifier:{SERIAL}"
BY_HAND = "D1 W1 V500 L1 T0.3 U0.3 K0.3 E0 S512"
AUTOMATIC_IDLE = "D2 W0 V0 L3 T0.3 U0.3 K0.3 E0 S128"


def _entry(report: str, connected: bool = True) -> dict:
    return {
        "bootloader_status": False, "dev_id": 85, "name": "", "status": connected,
        "common_status": f"M9400 {HEAD} {report}",
        "version": {"app_version": "40.226.003.552A.01.B01", "boot_version": "40.226.002.552A.00.B03",
                    "hard_version": ""},
    }


async def _polled(hass: HomeAssistant, model_key: str, listed: list) -> tuple:
    coordinator = build_coordinator(hass, DEVICE_MODELS[model_key])
    coordinator.protocol.platform_accessories = AsyncMock(return_value=listed)
    coordinator.protocol.accessory_command = AsyncMock()
    state = XtoolDeviceState()
    await coordinator._poll_platform_accessories(state)
    return coordinator, state


async def test_running_by_hand(hass: HomeAssistant, config_entry) -> None:
    coordinator, state = await _polled(hass, "M2_V2", [_entry(BY_HAND)])
    fields = state.connected_accessories[KEY].fields
    assert (fields["running"], fields["level"], fields["automatic"]) == (True, 1, False)
    assert (fields["version"], fields["sn"]) == ("40.226.003.552A.01.B01", SERIAL)
    coordinator.protocol.accessory_command.assert_not_awaited()


async def test_on_automatic_with_the_laser_idle(hass: HomeAssistant, config_entry) -> None:
    _, state = await _polled(hass, "M2_V2", [_entry(AUTOMATIC_IDLE)])
    fields = state.connected_accessories[KEY].fields
    assert (fields["running"], fields["level"], fields["automatic"]) == (False, 3, True)


def test_letters_in_the_serial_are_not_read_as_values() -> None:
    parse = ACCESSORY_DEFINITIONS["MiniPurifier"].parse_info
    fields = parse(f'A40.226.003.552A.01.B01 N"MXASD9W9L9" {AUTOMATIC_IDLE}')
    assert (fields["running"], fields["level"], fields["automatic"], fields["sn"]) == (False, 3, True, "MXASD9W9L9")


async def test_its_own_report_shows_at_once(hass: HomeAssistant, config_entry) -> None:
    coordinator, state = await _polled(hass, "M2_V2", [_entry(AUTOMATIC_IDLE)])
    m2 = M2WSV2Protocol("192.0.2.20")
    m2._dispatch_push({
        "type": "request", "method": "REPORT",
        "data": {"/v1/project/accessory/message": {
            "dev_id": 85, "message": f"M9400 {HEAD} D1 W1 V0 L2 T0.3 U0.3 K0.3 E0 S512",
        }},
    })
    coordinator._merge_platform_accessory_messages(state, m2.pending_accessory_messages)
    fields = state.connected_accessories[KEY].fields
    assert (fields["running"], fields["level"], fields["automatic"]) == (True, 2, False)


async def test_unplugged_it_is_not_there(hass: HomeAssistant, config_entry) -> None:
    _, state = await _polled(hass, "M2_V2", [_entry(AUTOMATIC_IDLE, connected=False)])
    assert state.connected_accessories == {}


async def test_its_entities_only_read(hass: HomeAssistant, config_entry) -> None:
    coordinator, state = await _polled(hass, "M2_V2", [_entry(BY_HAND)])
    coordinator.data = state
    entities = build_accessory_entities(coordinator, state.connected_accessories[KEY])
    # Firmware, serial, Running, Level and Automatic mode
    assert len(entities) == 5
    assert not any(isinstance(e, UpdateEntity) for e in entities)


async def test_a_laser_that_asks_its_accessories_leaves_it_alone(hass: HomeAssistant, config_entry) -> None:
    # No command for it is known, so an X1 does not ask it anything
    coordinator, state = await _polled(hass, "X1_V2", [_entry(BY_HAND)])
    assert state.connected_accessories == {}
    coordinator.protocol.accessory_command.assert_not_awaited()
