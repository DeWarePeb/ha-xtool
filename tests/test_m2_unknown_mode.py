"""An M2 mode the integration has no status for is named in the log.

An M2 on firmware 40.141.015 was twice in a mode missing from
``M2_MODE_MAP``; the status stayed ``unknown`` after a restart and
nothing said which mode it was.
"""

from __future__ import annotations

import logging
from typing import Any

import pytest

from custom_components.xtool.const import XtoolStatus
from custom_components.xtool.protocols import DEVICE_MODELS
from custom_components.xtool.protocols.base import XtoolDeviceState
from custom_components.xtool.protocols.ws_v2.protocol_m2 import M2WSV2Protocol

M2 = DEVICE_MODELS["M2_V2"]
SYNC_URL = "/v1/platform/device/state/sync"
STATE_URL = "/v1/platform/device/state"


class _M2(M2WSV2Protocol):
    def __init__(self, mode: str) -> None:
        super().__init__("192.0.2.20")
        self.set_model(M2)
        self._connected = True
        self.replies: dict[str, Any] = {SYNC_URL: {"curMode": {"mode": mode}}}

    async def request(self, url, method="GET", params=None, data=None, timeout=10.0, **_):
        return self.replies.get(url, {})


def _named(caplog: pytest.LogCaptureFixture, mode: str) -> int:
    return sum(
        1 for r in caplog.records
        if r.levelno == logging.WARNING and repr(mode) in r.getMessage()
    )


async def test_an_unmapped_mode_is_named_once_and_keeps_the_status(
    caplog: pytest.LogCaptureFixture,
) -> None:
    m2 = _M2("Idle")
    state = XtoolDeviceState()
    with caplog.at_level(logging.WARNING):
        await m2.poll_state(state)
        assert state.status == XtoolStatus.IDLE
        assert _named(caplog, "Idle") == 0
        m2.replies[SYNC_URL] = {"curMode": {"mode": "SomethingNew"}}
        await m2.poll_state(state)
        await m2.poll_state(state)
    assert state.status == XtoolStatus.IDLE
    assert _named(caplog, "SomethingNew") == 1


async def test_an_unmapped_mode_in_a_push_is_named(
    caplog: pytest.LogCaptureFixture,
) -> None:
    m2 = _M2("Idle")
    with caplog.at_level(logging.WARNING):
        m2._dispatch_push({"type": "request", "method": "REPORT", "data": {STATE_URL: {"mode": "OtherNew"}}})
    assert _named(caplog, "OtherNew") == 1
