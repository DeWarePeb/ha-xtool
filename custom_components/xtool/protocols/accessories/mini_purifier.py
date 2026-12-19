"""xTool AP2 Mini — the small purifier, as an M2 lists it.

Known only from an M2 (firmware 40.141.015) that lists it as accessory 85
and passes on its own ``M9400`` report. Nothing is known about commands
for it, so it is read only where the laser's list carries that report
(``listed_only``) and nothing is passed to it.
"""

from __future__ import annotations

from .base import AccessoryDefinition, AccessoryEntitySpec, quoted

MCODE_MINI_PURIFIER_INFO = "M9400"


def parse_mini_purifier_info(text: str) -> dict[str, object]:
    """Decode the AP2 Mini's ``M9400`` report (head stripped).

    Wire shape: ``A<version> N"<sn>" D<mode> W<running> V<…> L<level>
    T<…> U<…> K<…> E<…> S<…>``, e.g. ``A40.226.003.552A.01.B01 N"…" D1
    W1 V500 L1 T0.3 U0.3 K0.3 E0 S8``. Seen on the device: ``W`` is 1
    while it runs; ``L`` is the level, 1-3 (0 after it was switched off
    while running); ``D`` is 1 when switched on by hand and 2 on
    automatic, where it waits for the laser. ``V``, ``T``, ``U``, ``K``,
    ``E`` and ``S`` are not understood and not read.
    """
    fields: dict[str, object] = {
        "version": text.split(" ", 1)[0].removeprefix("A") or None,
        "sn": quoted(text, "N"),
    }
    values: dict[str, int] = {}
    for token in text.split()[1:]:
        if token[:1] in ("D", "W", "L") and token[1:].isdigit():
            values[token[0]] = int(token[1:])
    if "W" in values:
        fields["running"] = values["W"] != 0
    if "L" in values:
        fields["level"] = values["L"]
    if values.get("D") in (1, 2):
        fields["automatic"] = values["D"] == 2
    return fields


MINI_PURIFIER = AccessoryDefinition(
    type_id="MiniPurifier",
    friendly_name="xTool AP2 Mini",
    # Not known, and not used: nothing is passed to it
    prefix=b"",
    firmware_content_id="",
    info_mcode=MCODE_MINI_PURIFIER_INFO,
    parse_info=parse_mini_purifier_info,
    entities=(
        AccessoryEntitySpec("sensor", "version", field="version",
                            icon="mdi:numeric", entity_category="diagnostic"),
        AccessoryEntitySpec("sensor", "sn", field="sn",
                            icon="mdi:identifier", entity_category="diagnostic"),
        AccessoryEntitySpec("binary_sensor", "running", field="running",
                            device_class="running"),
        AccessoryEntitySpec("sensor", "level", field="level", icon="mdi:fan"),
        AccessoryEntitySpec("binary_sensor", "automatic", field="automatic",
                            icon="mdi:fan-auto"),
    ),
    platform_id=85,
    listed_only=True,
)
