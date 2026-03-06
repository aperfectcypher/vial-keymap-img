import re
from dataclasses import dataclass

from .keycode_names import (
    KEYCODE_NAMES,
    MOD_TAP_NAMES,
    MOD_WRAP_NAMES,
    SHIFT_STATE_KEYS,
)


@dataclass
class KeyDisplay:
    primary: str = ""
    secondary: str = ""
    hold: str = ""
    style: str = "normal"  # normal|transparent|empty|modtap|special


_RX_MOD_TAP = re.compile(r"^(\w+)_T\((.+)\)$")
_RX_LAYER = re.compile(r"^(MO|DF|TG|TT|OSL|TO)\((\d+)\)$")
_RX_TD = re.compile(r"^TD\((\d+)\)$")
_RX_LT = re.compile(r"^(?:LT(\d)\(|LT\((\d+),\s*)(.+)\)$")
_RX_SHIFT = re.compile(r"^([LR]SFT)\((.+)\)$")
_RX_PAIR = re.compile(r"^(\w+)\((.+)\)$")


def parse_keycode(kc: str, tap_dance: list | None = None, layer_names: list[str] | None = None) -> KeyDisplay:
    if kc is None or kc == "" or kc == "KC_NO":
        return KeyDisplay(style="empty")

    if isinstance(kc, (int, float)):
        if kc == -1:
            return KeyDisplay(style="empty")
        return KeyDisplay(primary=hex(int(kc)), style="special")

    if kc == "KC_TRNS":
        return KeyDisplay(primary="▽", style="transparent")

    # Mod-tap: LSFT_T(KC_D) -> primary=D, hold=LSft
    m = _RX_MOD_TAP.match(kc)
    if m:
        mod_key = m.group(1)
        inner_kc = m.group(2)
        inner = parse_keycode(inner_kc, tap_dance, layer_names)
        hold_name = MOD_TAP_NAMES.get(mod_key, mod_key)
        return KeyDisplay(
            primary=inner.primary,
            secondary=inner.secondary,
            hold=hold_name,
            style="modtap",
        )

    # Layer-tap: LT(n, KC_X) or LTn(KC_X)
    m = _RX_LT.match(kc)
    if m:
        layer_n = m.group(1) or m.group(2)
        inner_kc = m.group(3)
        inner = parse_keycode(inner_kc, tap_dance, layer_names)
        li = int(layer_n)
        if layer_names and li < len(layer_names):
            hold_label = layer_names[li]
        else:
            hold_label = f"L{layer_n}"
        return KeyDisplay(
            primary=inner.primary,
            secondary=inner.secondary,
            hold=hold_label,
            style="modtap",
        )

    # Layer keys: MO(n), TG(n), etc.
    m = _RX_LAYER.match(kc)
    if m:
        func = m.group(1)
        layer_n = int(m.group(2))
        if layer_names and layer_n < len(layer_names):
            label = f"{func}\n{layer_names[layer_n]}"
        else:
            label = f"{func}({layer_n})"
        return KeyDisplay(primary=label, style="special")

    # Tap dance: TD(n)
    m = _RX_TD.match(kc)
    if m:
        td_idx = int(m.group(1))
        if tap_dance and td_idx < len(tap_dance):
            td = tap_dance[td_idx]
            tap_kc = td[0] if td[0] != "KC_NO" else ""
            hold_kc = td[1] if td[1] != "KC_NO" else ""
            tap_display = parse_keycode(tap_kc, None, layer_names) if tap_kc else KeyDisplay()
            hold_display = parse_keycode(hold_kc, None, layer_names) if hold_kc else KeyDisplay()
            return KeyDisplay(
                primary=tap_display.primary or f"TD({td_idx})",
                hold=hold_display.primary if hold_display.primary else "",
                style="modtap" if hold_display.primary else "normal",
            )
        return KeyDisplay(primary=f"TD({td_idx})", style="special")

    # Shift wrap: LSFT(KC_9) -> resolve shifted output
    m = _RX_SHIFT.match(kc)
    if m:
        inner_kc = m.group(2)
        inner = parse_keycode(inner_kc, tap_dance, layer_names)
        # If the inner key has a shift-state label (like "(\n9"), use the shift part
        if inner_kc in SHIFT_STATE_KEYS:
            full_name = KEYCODE_NAMES.get(inner_kc, "")
            if "\n" in full_name:
                shifted, _base = full_name.split("\n", 1)
                return KeyDisplay(primary=shifted, style="normal")
        return KeyDisplay(primary=f"S+{inner.primary}", style="normal")

    # Other mod wraps: LCTL(kc), HYPR(kc), etc.
    m = _RX_PAIR.match(kc)
    if m:
        func = m.group(1)
        inner_kc = m.group(2)
        # Check if it's an OSM
        if func == "OSM":
            name = KEYCODE_NAMES.get(kc)
            if name:
                return _name_to_display(kc, name)
            return KeyDisplay(primary=kc, style="special")
        mod_name = MOD_WRAP_NAMES.get(func)
        if mod_name:
            inner = parse_keycode(inner_kc, tap_dance, layer_names)
            return KeyDisplay(
                primary=inner.primary,
                secondary=mod_name,
                style="normal",
            )
        # Unknown function - just display it
        return KeyDisplay(primary=kc, style="special")

    # Hex codes
    if kc.startswith("0x"):
        return KeyDisplay(primary=kc, style="special")

    # Named keycodes
    name = KEYCODE_NAMES.get(kc)
    if name:
        return _name_to_display(kc, name)

    # Fallback: strip KC_ prefix
    if kc.startswith("KC_"):
        return KeyDisplay(primary=kc[3:])
    return KeyDisplay(primary=kc)


def _name_to_display(kc: str, name: str) -> KeyDisplay:
    if kc in SHIFT_STATE_KEYS and "\n" in name:
        parts = name.split("\n", 1)
        return KeyDisplay(secondary=parts[0], primary=parts[1])
    if "\n" in name:
        return KeyDisplay(primary=name)
    return KeyDisplay(primary=name)
