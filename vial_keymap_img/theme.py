from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    # Colors
    bg: str = "#1e2030"
    key_fill: str = "#2a2d3d"
    key_border: str = "#3a3d4d"
    key_fill_dimmed: str = "#232636"
    key_border_dimmed: str = "#2e3142"
    text_color: str = "#c8d0e0"
    text_dimmed: str = "#555868"
    hold_color: str = "#6e7a9a"
    secondary_color: str = "#8a90a8"
    title_color: str = "#8a90a8"
    accent_color: str = "#7aa2f7"
    empty_fill: str = "#1e2030"

    # Sizes
    key_w: int = 64
    key_h: int = 64
    gap: int = 6
    split_gap: int = 48
    corner_radius: int = 8
    padding: int = 32

    # Fonts
    font_size_primary: int = 14
    font_size_secondary: int = 10
    font_size_hold: int = 9
    font_size_title: int = 16
    font_size_combo: int = 11

    # Layout
    title_bar_height: int = 32
    layer_spacing: int = 24
    section_spacing: int = 40
    combo_key_w: int = 56
    combo_key_h: int = 28


DEFAULT_THEME = Theme()
