import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .keycode import KeyDisplay, parse_keycode
from .layout import KeyPos, calculate_positions, detect_layout
from .theme import DEFAULT_THEME, Theme
from .vil_parser import VilData

_RX_INNER = re.compile(r"^\w+\((.+)\)$")


def _base_keycode(kc: str) -> str:
    """Extract the inner/base keycode: LGUI_T(KC_Q) -> KC_Q, KC_A -> KC_A."""
    m = _RX_INNER.match(kc)
    if m:
        return m.group(1)
    return kc


def _load_font(size: int, scale: int, font_path: str | None = None) -> ImageFont.FreeTypeFont:
    actual_size = size * scale
    if font_path:
        return ImageFont.truetype(font_path, actual_size)
    for name in [
        "/usr/share/fonts/noto/NotoSansMono-Regular.ttf",
        "/usr/share/fonts/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    ]:
        if Path(name).exists():
            return ImageFont.truetype(name, actual_size)
    return ImageFont.load_default(actual_size)


class Renderer:
    def __init__(self, vil: VilData, theme: Theme = DEFAULT_THEME, scale: int = 2,
                 layer_names: list[str] | None = None, font_path: str | None = None):
        self.vil = vil
        self.theme = theme
        self.scale = scale
        self.font_path = font_path
        self.layer_names = layer_names or self._default_layer_names()

        self.font_primary = _load_font(theme.font_size_primary, scale, font_path)
        self.font_secondary = _load_font(theme.font_size_secondary, scale, font_path)
        self.font_hold = _load_font(theme.font_size_hold, scale, font_path)
        self.font_title = _load_font(theme.font_size_title, scale, font_path)
        self.font_combo = _load_font(theme.font_size_combo, scale, font_path)

        self.s = scale

        # Detect layout from layer 0
        self.key_positions = detect_layout(self.vil.layers[0])
        self.key_positions, self.layer_w, self.layer_h = calculate_positions(
            self.key_positions,
            theme.key_w, theme.key_h, theme.gap, theme.split_gap, theme.padding,
        )

        # Build base-keycode -> position index map from layer 0
        self._kc_to_idx: dict[str, int] = {}
        flat0 = self._flatten_layer(0)
        for i, kc in enumerate(flat0):
            if kc == -1 or kc == "KC_NO" or kc == "KC_TRNS":
                continue
            # Store both full keycode and base keycode
            self._kc_to_idx[kc] = i
            base = _base_keycode(kc)
            if base != kc:
                self._kc_to_idx.setdefault(base, i)

        # Resolve combo positions
        self._combo_positions = self._resolve_combo_positions()

    def _flatten_layer(self, layer_idx: int) -> list:
        flat = []
        for row in self.vil.layers[layer_idx]:
            for key in row:
                if key != -1:
                    flat.append(key)
        return flat

    def _resolve_combo_positions(self) -> list[dict]:
        """For each combo, find key position indices for all triggers."""
        results = []
        for combo in self.vil.combos:
            trigger_indices = []
            for trig in combo["triggers"]:
                # Try exact match first, then base keycode
                idx = self._kc_to_idx.get(trig)
                if idx is None:
                    idx = self._kc_to_idx.get(_base_keycode(trig))
                if idx is not None:
                    trigger_indices.append(idx)
            if len(trigger_indices) >= 2:
                results.append({
                    "indices": trigger_indices,
                    "output": combo["output"],
                })
        return results

    def _default_layer_names(self) -> list[str]:
        defaults = ["Base", "Nav", "Mouse", "Num", "Fn", "Media", "Sym", "Adj"]
        count = self.vil.active_layer_count
        names = []
        for i in range(count):
            names.append(defaults[i] if i < len(defaults) else f"L{i}")
        return names

    def render_all(self, no_extras: bool = False) -> Image.Image:
        s = self.s
        t = self.theme
        active = self.vil.active_layer_count

        layer_block_h = t.title_bar_height + self.layer_h
        total_h = t.padding + active * (layer_block_h + t.layer_spacing)

        extras_h = 0
        if not no_extras:
            if self.vil.key_overrides:
                extras_h += self._ko_section_height()

        total_h += extras_h + t.padding

        img = Image.new("RGB", (self.layer_w * s, total_h * s), t.bg)
        draw = ImageDraw.Draw(img)

        y_offset = t.padding
        for layer_idx in range(active):
            self._render_layer(draw, layer_idx, 0, y_offset)
            y_offset += layer_block_h + t.layer_spacing

        if not no_extras:
            if self.vil.key_overrides:
                y_offset = self._render_key_overrides(draw, y_offset)

        return img

    def render_layer(self, layer_idx: int) -> Image.Image:
        s = self.s
        t = self.theme
        h = t.title_bar_height + self.layer_h + t.padding * 2
        img = Image.new("RGB", (self.layer_w * s, h * s), t.bg)
        draw = ImageDraw.Draw(img)
        self._render_layer(draw, layer_idx, 0, t.padding)
        return img

    def render_extras(self) -> Image.Image | None:
        s = self.s
        t = self.theme
        total_h = t.padding
        if self.vil.key_overrides:
            total_h += self._ko_section_height()
        if total_h <= t.padding:
            return None
        total_h += t.padding
        img = Image.new("RGB", (self.layer_w * s, total_h * s), t.bg)
        draw = ImageDraw.Draw(img)
        y = t.padding
        if self.vil.key_overrides:
            y = self._render_key_overrides(draw, y)
        return img

    def _render_layer(self, draw: ImageDraw.Draw, layer_idx: int, x_offset: int, y_offset: int):
        s = self.s
        t = self.theme

        # Title bar
        name = self.layer_names[layer_idx] if layer_idx < len(self.layer_names) else f"L{layer_idx}"
        title = f"Layer {layer_idx} - {name}"
        draw.text(
            (int((x_offset + t.padding) * s), int(y_offset * s)),
            title, fill=t.title_color, font=self.font_title,
        )

        key_y_offset = y_offset + t.title_bar_height
        flat_keys = self._flatten_layer(layer_idx)

        for i, kpos in enumerate(self.key_positions):
            if i >= len(flat_keys):
                break
            kc = flat_keys[i]
            kd = parse_keycode(kc, self.vil._raw_tap_dance, self.layer_names)

            dimmed = False
            if kd.style == "transparent" and layer_idx > 0:
                resolved = self._resolve_transparent(i, layer_idx)
                if resolved:
                    kd = resolved
                    dimmed = True

            px = int((kpos.x + x_offset) * s)
            py = int((kpos.y + key_y_offset) * s)
            self._draw_key(draw, px, py, kd, dimmed)

        # Draw combos on layer 0 only
        if layer_idx == 0 and self._combo_positions:
            self._render_combos_on_layer(draw, x_offset, key_y_offset)

    def _render_combos_on_layer(self, draw: ImageDraw.Draw, x_offset: int, key_y_offset: int):
        """Draw combo output labels between trigger keys."""
        s = self.s
        t = self.theme
        gap = t.gap

        for combo in self._combo_positions:
            indices = combo["indices"]
            output = combo["output"]

            pos_a = self.key_positions[indices[0]]
            pos_b = self.key_positions[indices[1]]

            # Key edges in unscaled coords (top-left corner based)
            ax = pos_a.x + x_offset
            ay = pos_a.y + key_y_offset
            bx = pos_b.x + x_offset
            by = pos_b.y + key_y_offset

            out_kd = parse_keycode(output, self.vil._raw_tap_dance, self.layer_names)
            label = out_kd.primary.replace("\n", "")
            if not label:
                continue

            bbox = self.font_combo.getbbox(label)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            label_w = tw / s
            label_h = th / s

            # Center-to-center distances
            dx = (bx + t.key_w / 2) - (ax + t.key_w / 2)
            dy = (by + t.key_h / 2) - (ay + t.key_h / 2)

            if abs(dx) < t.key_w * 0.5:
                # Same column (vertically adjacent) - place in the gap between rows
                # Gap center is between bottom of upper key and top of lower key
                upper_y = min(ay, by)
                gap_center_y = upper_y + t.key_h + gap / 2
                gap_center_x = ax + t.key_w / 2
                # Offset to the left of the keys so it doesn't overlap
                lx = int((gap_center_x - t.key_w / 2 - label_w - gap) * s)
                ly = int((gap_center_y - label_h / 2) * s)
            elif abs(dy) < t.key_h * 0.5:
                # Same row (horizontally adjacent) - place in the gap between keys
                left_x = min(ax, bx)
                gap_center_x = left_x + t.key_w + gap / 2
                gap_center_y = ay + t.key_h / 2
                # Place above the row in the gap
                lx = int((gap_center_x - label_w / 2) * s)
                ly = int((gap_center_y - t.key_h / 2 - label_h - 2) * s)
            else:
                # Diagonal - place at the corner where the two keys meet
                mx = (ax + bx) / 2 + t.key_w / 2
                my = (ay + by) / 2 + t.key_h / 2
                lx = int((mx - label_w / 2) * s)
                ly = int((my - label_h / 2) * s)

            # Draw background pill + text with minimum size
            pad_x = 8 * s
            pad_y = 8 * s
            min_w = 36 * s
            pill_w = max(tw + pad_x * 2, min_w)
            pill_h = th + pad_y * 2
            pill_x = lx + tw // 2 - pill_w // 2
            pill_y = ly + th // 2 - pill_h // 2
            draw.rounded_rectangle(
                [pill_x, pill_y, pill_x + pill_w, pill_y + pill_h],
                radius=4 * s,
                fill=t.bg,
                outline=t.accent_color,
            )
            draw.text((lx, ly), label, fill=t.accent_color, font=self.font_combo)

    def _resolve_transparent(self, key_idx: int, from_layer: int) -> KeyDisplay | None:
        for li in range(from_layer - 1, -1, -1):
            flat = self._flatten_layer(li)
            if key_idx < len(flat):
                kc = flat[key_idx]
                if kc != "KC_TRNS":
                    return parse_keycode(kc, self.vil._raw_tap_dance, self.layer_names)
        return None

    def _draw_key(self, draw: ImageDraw.Draw, x: int, y: int, kd: KeyDisplay, dimmed: bool = False):
        s = self.s
        t = self.theme
        w = t.key_w * s
        h = t.key_h * s
        r = t.corner_radius * s

        if kd.style == "empty":
            return

        fill = t.key_fill_dimmed if dimmed else t.key_fill
        border = t.key_border_dimmed if dimmed else t.key_border
        text_col = t.text_dimmed if dimmed else t.text_color
        secondary_col = t.text_dimmed if dimmed else t.secondary_color
        hold_col = t.text_dimmed if dimmed else t.hold_color

        draw.rounded_rectangle([x, y, x + w, y + h], radius=r, fill=fill, outline=border)

        cx = x + w // 2
        cy = y + h // 2

        if kd.hold:
            cy = y + h * 2 // 5

        if kd.secondary:
            sx = x + 5 * s
            sy = y + 3 * s
            draw.text((sx, sy), kd.secondary, fill=secondary_col, font=self.font_secondary)

        if kd.primary:
            lines = kd.primary.split("\n")
            line_h = self.font_primary.size + 2 * s
            total_text_h = len(lines) * line_h
            start_y = cy - total_text_h // 2
            for i, line in enumerate(lines):
                bbox = self.font_primary.getbbox(line)
                tw = bbox[2] - bbox[0]
                tx = cx - tw // 2
                ty = start_y + i * line_h
                while tw > w - 6 * s and len(line) > 2:
                    line = line[:-1]
                    bbox = self.font_primary.getbbox(line)
                    tw = bbox[2] - bbox[0]
                    tx = cx - tw // 2
                draw.text((tx, ty), line, fill=text_col, font=self.font_primary)

        if kd.hold:
            hold_lines = kd.hold.split("\n")
            for i, hline in enumerate(hold_lines):
                bbox = self.font_hold.getbbox(hline)
                tw = bbox[2] - bbox[0]
                hx = cx - tw // 2
                hy = y + h - (len(hold_lines) - i) * (self.font_hold.size + 1 * s) - 2 * s
                draw.text((hx, hy), hline, fill=hold_col, font=self.font_hold)

    def _ko_section_height(self) -> int:
        t = self.theme
        return t.section_spacing + t.title_bar_height + len(self.vil.key_overrides) * (t.combo_key_h + t.gap + 16) + t.gap

    def _render_key_overrides(self, draw: ImageDraw.Draw, y_start: int) -> int:
        s = self.s
        t = self.theme
        from .keycode_names import TRIGGER_MOD_NAMES

        y = y_start + t.section_spacing
        draw.text(
            (int(t.padding * s), int(y * s)),
            "Key Overrides", fill=t.accent_color, font=self.font_title,
        )
        y += t.title_bar_height

        for idx, ko in enumerate(self.vil.key_overrides):
            cy = y + idx * (t.combo_key_h + t.gap + 16)
            x_pos = t.padding

            trigger_mods = ko.get("trigger_mods", 0)
            mod_name = TRIGGER_MOD_NAMES.get(trigger_mods, f"Mod{trigger_mods}")

            trigger_kd = parse_keycode(ko["trigger"], None, self.layer_names)
            draw.text(
                (int(x_pos * s), int((cy + 6) * s)),
                f"{mod_name} +", fill=t.text_dimmed, font=self.font_combo,
            )
            x_pos += 50
            self._draw_mini_key(draw, int(x_pos * s), int(cy * s), trigger_kd)
            x_pos += t.combo_key_w + 8

            draw.text(
                (int(x_pos * s), int((cy + 6) * s)),
                "→", fill=t.text_dimmed, font=self.font_combo,
            )
            x_pos += 16

            repl_kd = parse_keycode(ko["replacement"], None, self.layer_names)
            self._draw_mini_key(draw, int(x_pos * s), int(cy * s), repl_kd)

        return y + len(self.vil.key_overrides) * (t.combo_key_h + t.gap + 16)

    def _draw_mini_key(self, draw: ImageDraw.Draw, x: int, y: int, kd: KeyDisplay):
        s = self.s
        t = self.theme
        w = t.combo_key_w * s
        h = t.combo_key_h * s
        r = (t.corner_radius // 2) * s

        if kd.style == "empty":
            return

        draw.rounded_rectangle([x, y, x + w, y + h], radius=r, fill=t.key_fill, outline=t.key_border)

        label = kd.primary.replace("\n", " ")
        bbox = self.font_combo.getbbox(label)
        tw = bbox[2] - bbox[0]
        while tw > w - 4 * s and len(label) > 2:
            label = label[:-1]
            bbox = self.font_combo.getbbox(label)
            tw = bbox[2] - bbox[0]

        cx = x + w // 2 - tw // 2
        cy_text = y + h // 2 - self.font_combo.size // 2
        draw.text((cx, cy_text), label, fill=t.text_color, font=self.font_combo)
