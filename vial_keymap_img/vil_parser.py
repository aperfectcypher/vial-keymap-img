import json
from dataclasses import dataclass, field


@dataclass
class VilData:
    layers: list[list[list[str]]] = field(default_factory=list)
    combos: list[dict] = field(default_factory=list)
    tap_dance: list[list] = field(default_factory=list)
    key_overrides: list[dict] = field(default_factory=list)
    macros: list[list] = field(default_factory=list)
    active_layer_count: int = 0


def load_vil(path: str) -> VilData:
    with open(path) as f:
        data = json.load(f)

    vil = VilData()
    vil.layers = data.get("layout", [])

    # Some .vil files use "layers" (flat key list per layer) instead of
    # "layout" (rows of keys).  We need row structure for layout detection.
    if not vil.layers and "layers" in data:
        raise SystemExit(
            "Error: This .vil file uses a flat 'layers' format without row "
            "structure.\nOnly files exported with 'layout' (rows) are "
            "supported. Re-export from Vial with File → Save As."
        )
    if not vil.layers:
        raise SystemExit("Error: No layout data found in .vil file.")
    vil.macros = data.get("macro", [])

    # Filter active tap dances (at least one non-KC_NO entry in tap or hold)
    raw_td = data.get("tap_dance", [])
    vil.tap_dance = [
        td for td in raw_td
        if td[0] != "KC_NO" or td[1] != "KC_NO"
    ]
    # Keep the full list for index-based lookup
    vil._raw_tap_dance = raw_td

    # Filter active combos (not all KC_NO triggers)
    raw_combos = data.get("combo", [])
    for combo in raw_combos:
        triggers = combo[:-1]  # All but last element (output)
        output = combo[-1]
        if output == "KC_NO":
            continue
        active_triggers = [t for t in triggers if t != "KC_NO"]
        if len(active_triggers) >= 2:
            vil.combos.append({
                "triggers": active_triggers,
                "output": output,
            })

    # Filter active key overrides
    raw_ko = data.get("key_override", [])
    for ko in raw_ko:
        if ko.get("trigger", "KC_NO") != "KC_NO":
            vil.key_overrides.append(ko)

    # Count active layers
    vil.active_layer_count = _count_active_layers(vil.layers)

    return vil


def _count_active_layers(layers: list) -> int:
    count = 1  # Layer 0 always active
    for i in range(1, len(layers)):
        if _layer_has_content(layers[i]):
            count = i + 1
    return count


def _layer_has_content(layer: list) -> bool:
    for row in layer:
        for key in row:
            if key != "KC_TRNS" and key != "KC_NO" and key != -1:
                return True
    return False
