import argparse
from pathlib import Path

from .renderer import Renderer
from .theme import DEFAULT_THEME
from .vil_parser import load_vil


def main():
    parser = argparse.ArgumentParser(
        prog="vial_keymap_img",
        description="Generate PNG images from Vial keymap (.vil) files",
    )
    parser.add_argument("input", help="Path to .vil file")
    parser.add_argument("-o", "--output", help="Output path (default: <input>_keymap.png)")
    parser.add_argument("--per-layer", action="store_true", help="One image per layer")
    parser.add_argument("--layer-names", help="Comma-separated custom layer names")
    parser.add_argument("--scale", type=int, default=2, help="Scale factor (default: 2)")
    parser.add_argument("--no-extras", action="store_true", help="Omit combos/tap-dance/overrides")
    parser.add_argument("--font", help="Custom TTF font path")

    args = parser.parse_args()

    vil = load_vil(args.input)
    input_path = Path(args.input)
    output_path = Path(args.output) if args.output else input_path.with_name(input_path.stem + "_keymap.png")

    layer_names = args.layer_names.split(",") if args.layer_names else None

    renderer = Renderer(
        vil,
        theme=DEFAULT_THEME,
        scale=args.scale,
        layer_names=layer_names,
        font_path=args.font,
    )

    if args.per_layer:
        for i in range(vil.active_layer_count):
            layer_path = output_path.with_name(f"{output_path.stem}_L{i}{output_path.suffix}")
            img = renderer.render_layer(i)
            img.save(str(layer_path))
            print(f"Saved {layer_path}")
        extras = renderer.render_extras()
        if extras and not args.no_extras:
            extras_path = output_path.with_name(f"{output_path.stem}_extras{output_path.suffix}")
            extras.save(str(extras_path))
            print(f"Saved {extras_path}")
    else:
        img = renderer.render_all(no_extras=args.no_extras)
        img.save(str(output_path))
        print(f"Saved {output_path}")
