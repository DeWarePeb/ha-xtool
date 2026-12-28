"""The M2's Last job time stays the job's time once the job has ended.

An M2 on firmware 40.141.015 counts the statistics' ``singleTime`` from
the start of a job and goes on counting after the job: a job of 600 s
that ended at 21:17 read 602 at its end and 7994 two hours later, with
the laser asleep.
"""

from __future__ import annotations

from typing import Any

from custom_components.xtool.const import XtoolStatus
from custom_components.xtool.protocols import DEVICE_MODELS
from custom_components.xtool.protocols.base import XtoolDeviceState
from custom_components.xtool.protocols.ws_v2.protocol_m2 import M2WSV2Protocol

M2 = DEVICE_MODELS["M2_V2"]
STATS_URL = "/v1/project/process/statistics"
SYNC_URL = "/v1/platform/device/state/sync"
TASK = "c0ffee00-0000-0000-0000-0000000000m2"


class _M2(M2WSV2Protocol):
    def __init__(self) -> None:
        super().__init__("192.0.2.20")
        self.set_model(M2)
        self._connected = True
        self.replies: dict[str, Any] = {}

    async def request(self, url, method="GET", params=None, data=None, timeout=10.0, **_):
        return self.replies.get(url, {})

    async def read(self, mode: str, single: int) -> XtoolDeviceState:
        self.replies[SYNC_URL] = {"curMode": {"mode": mode}}
        self.replies[STATS_URL] = {"singleTime": str(single), "totalTime": "9000", "count": "4"}
        self._m2_poll_counter = 0
        state = XtoolDeviceState()
        await self.poll_state(state)
        return state


def _process(action: str) -> dict:
    return {
        "type": "request", "method": "NOTIFY-RECORD",
        "data": [{"name": "/v1/platform/device/process", "content": {"action": action, "taskId": TASK}}],
    }


async def test_the_time_stops_at_the_end_of_the_job() -> None:
    m2 = _M2()
    m2._dispatch_push(_process("start"))
    assert (await m2.read("WorkPlay", 542)).last_job_time_seconds == 542
    assert (await m2.read("WorkPlay", 572)).last_job_time_seconds == 572
    m2._dispatch_push(_process("finish"))
    state = await m2.read("Idle", 602)
    assert (state.status, state.task_time, state.last_job_time_seconds) == (XtoolStatus.IDLE, 602, 602)
    # The laser counts on; the job's time does not
    assert (await m2.read("Idle", 632)).last_job_time_seconds == 602
    assert (await m2.read("Sleep", 7994)).last_job_time_seconds == 602


async def test_a_time_that_moves_while_idle_is_not_a_jobs_time() -> None:
    """After a start of Home Assistant, with the laser idle."""
    m2 = _M2()
    assert not (await m2.read("Sleep", 7051)).last_job_time_seconds
    assert not (await m2.read("Sleep", 7083)).last_job_time_seconds


async def test_a_time_that_stands_still_while_idle_is_the_last_jobs() -> None:
    """A laser that keeps the finished job's time in the statistics."""
    m2 = _M2()
    await m2.read("Idle", 300)
    assert (await m2.read("Idle", 300)).last_job_time_seconds == 300
