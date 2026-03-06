# vial-keymap-img

Generate PNG images from [Vial](https://get.vial.today/) keymap files (`.vil`).

Renders all active layers with transparent key resolution, plus combos, tap dance, and key override sections.

![Example keymap output](example.png)

## Features

- Auto-detects split keyboard geometry from the `.vil` file (no config needed)
- All active layers stacked vertically in one image
- Transparent keys show the resolved key from the layer below, dimmed
- Mod-tap and layer-tap keys show both tap and hold labels
- Combos, tap dance, and key override sections below the layers
- `--per-layer` flag for separate images per layer
- Single dependency: [Pillow](https://pillow.readthedocs.io/)

## Requirements

- Python 3.11+
- Pillow (`pip install Pillow`)

## Usage

```
python -m vial_keymap_img input.vil [options]
```

### Options

| Flag | Description |
|------|-------------|
| `-o, --output FILE` | Output path (default: `<input>_keymap.png`) |
| `--per-layer` | One image per layer + a separate extras image |
| `--layer-names "Base,Nav,Mouse"` | Custom layer names (comma-separated) |
| `--scale N` | Scale factor, default `2` (for crisp HiDPI output) |
| `--no-extras` | Omit combos/tap-dance/key-overrides section |
| `--font FILE` | Path to a custom TTF font |

### Examples

```sh
# Basic usage
python -m vial_keymap_img ~/keymaps/mine.vil

# Custom output path and layer names
python -m vial_keymap_img mine.vil -o keymap.png --layer-names "Base,Nav,Mouse,Num"

# One image per layer
python -m vial_keymap_img mine.vil --per-layer

# Skip extras, use custom font
python -m vial_keymap_img mine.vil --no-extras --font /usr/share/fonts/TTF/FiraCode-Regular.ttf
```

## Supported keyboards

Any split keyboard exported from Vial whose `.vil` file uses the `layout` key (rows of keys). This includes Corne, Piantor, Sofle, and most other split boards.

Files exported in the flat `layers` format (without row structure) are not supported — re-export from Vial with **File → Save As** to get a compatible file.

## File format

`.vil` files are JSON exported directly from Vial's **File → Save As** menu. The tool reads:

- `layout` — key assignments per layer (rows of keycodes)
- `combo` — combo definitions
- `tap_dance` — tap dance entries
- `key_override` — key override entries
- `macro` — macro definitions (used for label resolution)
