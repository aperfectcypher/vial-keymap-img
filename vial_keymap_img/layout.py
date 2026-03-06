from dataclasses import dataclass


@dataclass
class KeyPos:
    x: float
    y: float
    w: float
    h: float
    row: int
    col: int
    half: str  # "left" or "right"
    is_thumb: bool = False


def detect_layout(layer0: list[list]) -> list[KeyPos]:
    """Auto-detect split keyboard geometry from layer 0's -1 spacer pattern.

    Each row in the Vial layout is a flat list. Rows with -1 spacers mixed with
    real keys are thumb rows. The -1 entries at the start indicate the offset.
    For the right half, columns are typically reversed.
    """
    rows = layer0
    num_rows = len(rows)
    if num_rows == 0:
        return []

    cols_per_row = len(rows[0])

    # Classify rows: find which rows are "spacer" rows (contain -1 mixed with keys)
    # and which are full rows
    left_rows = []
    right_rows = []

    # Split rows into left/right halves
    # In Vial exports, left half rows come first, then right half rows
    half_count = num_rows // 2
    left_raw = rows[:half_count]
    right_raw = rows[half_count:]

    left_keys = _parse_half(left_raw, "left", cols_per_row)
    right_keys = _parse_half(right_raw, "right", cols_per_row, reverse_cols=True)

    return left_keys + right_keys


def _parse_half(rows: list[list], half: str, cols_per_row: int, reverse_cols: bool = False) -> list[KeyPos]:
    keys = []
    finger_rows = []
    thumb_rows = []

    for row_idx, row in enumerate(rows):
        spacer_count = sum(1 for k in row if k == -1)
        real_count = len(row) - spacer_count
        # A thumb row has spacers mixed with real keys (spacers at start)
        if 0 < spacer_count < len(row):
            thumb_rows.append((row_idx, row))
        elif spacer_count == 0:
            finger_rows.append((row_idx, row))

    # Process finger rows
    for row_idx, row in finger_rows:
        for col_idx, key in enumerate(row):
            if key == -1:
                continue
            actual_col = (cols_per_row - 1 - col_idx) if reverse_cols else col_idx
            keys.append(KeyPos(
                x=0, y=0,  # Calculated later
                w=1, h=1,
                row=row_idx,
                col=actual_col,
                half=half,
                is_thumb=False,
            ))

    # Process thumb rows
    for row_idx, row in thumb_rows:
        real_keys = [(i, k) for i, k in enumerate(row) if k != -1]
        spacer_count = sum(1 for k in row if k == -1)
        for key_idx, (orig_col, key) in enumerate(real_keys):
            actual_col = (len(real_keys) - 1 - key_idx) if reverse_cols else key_idx
            keys.append(KeyPos(
                x=0, y=0,
                w=1, h=1,
                row=row_idx,
                col=actual_col,
                half=half,
                is_thumb=True,
            ))

    return keys


def calculate_positions(keys: list[KeyPos], key_w: int, key_h: int, gap: int, split_gap: int, padding: int) -> tuple[list[KeyPos], int, int]:
    """Calculate pixel positions for all keys. Returns (keys, total_width, total_height)."""
    if not keys:
        return keys, 0, 0

    left_keys = [k for k in keys if k.half == "left"]
    right_keys = [k for k in keys if k.half == "right"]

    left_finger = [k for k in left_keys if not k.is_thumb]
    left_thumb = [k for k in left_keys if k.is_thumb]
    right_finger = [k for k in right_keys if not k.is_thumb]
    right_thumb = [k for k in right_keys if k.is_thumb]

    # Determine grid dimensions
    left_finger_rows = sorted(set(k.row for k in left_finger)) if left_finger else []
    left_finger_cols = max((k.col for k in left_finger), default=0) + 1 if left_finger else 0
    right_finger_rows = sorted(set(k.row for k in right_finger)) if right_finger else []
    right_finger_cols = max((k.col for k in right_finger), default=0) + 1 if right_finger else 0

    step = key_w + gap

    # Position left finger keys
    for k in left_finger:
        row_visual = left_finger_rows.index(k.row)
        k.x = padding + k.col * step
        k.y = padding + row_visual * step

    # Position left thumb keys (centered below finger rows, shifted right)
    if left_thumb:
        thumb_count = len(left_thumb)
        left_width = left_finger_cols * step
        thumb_total = thumb_count * step
        thumb_start_x = padding + left_width - thumb_total
        thumb_y = padding + len(left_finger_rows) * step + gap
        for i, k in enumerate(sorted(left_thumb, key=lambda k: k.col)):
            k.x = thumb_start_x + i * step
            k.y = thumb_y

    # Position right finger keys
    right_offset_x = padding + left_finger_cols * step + split_gap
    for k in right_finger:
        row_visual = right_finger_rows.index(k.row)
        k.x = right_offset_x + k.col * step
        k.y = padding + row_visual * step

    # Position right thumb keys (below finger rows, shifted left)
    if right_thumb:
        thumb_count = len(right_thumb)
        thumb_y = padding + len(right_finger_rows) * step + gap
        for i, k in enumerate(sorted(right_thumb, key=lambda k: k.col)):
            k.x = right_offset_x + i * step
            k.y = thumb_y

    # Calculate total dimensions
    all_keys = left_keys + right_keys
    max_x = max(k.x + key_w for k in all_keys) + padding
    max_y = max(k.y + key_h for k in all_keys) + padding

    return keys, int(max_x), int(max_y)


def get_key_at_index(keys: list[KeyPos], index: int) -> KeyPos | None:
    if 0 <= index < len(keys):
        return keys[index]
    return None
