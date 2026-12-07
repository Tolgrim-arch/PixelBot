"""Contact sheets for quick visual iteration, never an approval record."""

import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw

from pixelai.color import gray_from_relative_y, relative_y_srgb
from pixelai.contour_steps import analyze_steps, parse_step_selection, step_overlay
from pixelai.filters import outside_background
from pixelai.visual_marks import CHANGE_COLORS, pixel_change_map

PAPER = "#f2ede0"
INK = "#22242e"
SUPPORTED_PIXELS = 16_000_000


def _composite(sprite, background):
    base = Image.new("RGBA", sprite.size, background)
    return Image.alpha_composite(base, sprite).convert("RGB")


@lru_cache(maxsize=4096)
def _neutral(rgb):
    return gray_from_relative_y(relative_y_srgb(rgb))


def _context_values(context):
    """Remove hue from the displayed, already-composited RGB image."""
    pixels = getattr(context, "get_flattened_data", context.getdata)
    return Image.frombytes("L", context.size, bytes(map(_neutral, pixels())))


def _shape(sprite):
    # Deliberately show occupied pixels, even for deliberately translucent VFX.
    alpha = sprite.getchannel("A")
    return alpha.point([0] + [255] * 255)


def _review_views(sprite, context, zoom, values, native_shape):
    dark = _composite(sprite, INK)
    silhouette = Image.new("RGB", sprite.size, INK)
    silhouette.paste("#ffffff", (0, 0, *sprite.size), _shape(sprite))

    def enlarge(view):
        return view.resize((view.width * zoom, view.height * zoom), Image.Resampling.NEAREST)

    views = (dark, context, enlarge(dark), enlarge(context), enlarge(silhouette))
    if native_shape:
        views = (silhouette,) + views
    if values:
        gray = _context_values(context)
        views += (gray, enlarge(gray))
    return views


def _open_reference(path, zoom):
    with Image.open(path, formats=("PNG",)) as source:
        if source.is_animated or source.info.get("default_image"):
            raise ValueError("--reference requires a single-frame PNG")
        if source.width * source.height * zoom * zoom > SUPPORTED_PIXELS:
            raise ValueError("Reference too large for preview; crop it at native size or reduce --zoom")
        return source.convert("RGBA")


def _compare(before, after):
    visible_changes = sum(
        first != second and (first[3] > 0 or second[3] > 0)
        for first, second in zip(before.getdata(), after.getdata())
    )
    shape_changes = sum(a != b for a, b in zip(_shape(before).getdata(), _shape(after).getdata()))
    if not visible_changes:
        kind = "identical_visible_pixels"
    elif not shape_changes:
        kind = "same_silhouette"
    else:
        kind = "silhouette_changed"
    return {"kind": kind, "changed_visible_pixels": visible_changes, "changed_silhouette_pixels": shape_changes}


def _check_edge_only(before, after):
    """Audit a recolor against the original perimeter, not its edited perimeter."""
    outside = outside_background(before, include_shadows=False)
    violations = {"alpha_changed": 0, "outside_perimeter": 0}
    examples = []
    perimeter_changes = 0
    for i, (first, second) in enumerate(zip(before.pixels, after.pixels, strict=True)):
        if first == second or not (first[3] or second[3]):
            continue
        x, y = i % before.width, i // before.width
        if first[3] != second[3]:
            reason = "alpha_changed"
        elif not any(
            not before.in_bounds(nx, ny) or (nx, ny) in outside
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
        ):
            reason = "outside_perimeter"
        else:
            perimeter_changes += 1
            continue
        violations[reason] += 1
        if len(examples) < 16:
            examples.append({"x": x, "y": y, "reason": reason})
    return {"passed": not any(violations.values()), "recolored_perimeter_pixels": perimeter_changes,
            "violations": violations, "examples": examples}


_ORTHOGONAL = ((0, -1), (-1, 0), (1, 0), (0, 1))
_RIM_COLOR = "#ff947d"


def _required_rims(baseline, seeds, frame):
    """Select distinct enclosed holes and the transparent side of each rim."""
    openings = []
    seen = set()
    for x, y in seeds:
        origin = (x, y)
        if origin in seen:
            continue
        label = f"--require-inner-rim {x} {y} (frame {frame})"
        if not baseline.in_bounds(x, y) or baseline.get_pixel(x, y)[3]:
            raise ValueError(f"{label} must select a transparent baseline pixel")
        hole = {origin}
        boundary = set()
        todo = [origin]
        while todo:
            u, v = todo.pop()
            if u in (0, baseline.width - 1) or v in (0, baseline.height - 1):
                raise ValueError(f"{label} connects to the canvas edge; use --keep-open for an open notch")
            for dx, dy in _ORTHOGONAL:
                nx, ny = u + dx, v + dy
                if baseline.get_pixel(nx, ny)[3]:
                    boundary.add((u, v))
                elif (nx, ny) not in hole:
                    hole.add((nx, ny))
                    todo.append((nx, ny))
        center = hole - boundary
        if not center:
            raise ValueError(f"{label} has no room for a 1px rim and an open center; widen the baseline hole")
        seen.update(hole)
        openings.append((origin, sorted(boundary, key=lambda p: (p[1], p[0])), center))
    return openings


def _review_rims(after, openings):
    records = []
    all_missing = []
    for origin, boundary, center in openings:
        missing = [p for p in boundary if after.get_pixel(*p)[3] != 255]
        open_pixels = sum(not after.get_pixel(*p)[3] for p in center)
        records.append({
            "selection": list(origin), "expected_pixels": len(boundary),
            "missing_pixels": len(missing), "missing_examples": [list(p) for p in missing[:24]],
            "transparent_center_pixels": open_pixels, "passed": not missing and open_pixels > 0,
        })
        all_missing.extend(missing)
    return records, all_missing


def _check_outline_stage(before, after, keep_open):
    """Compare final art to the deliberately unoutlined body on the same grid."""
    violations = {"body_changed": 0, "outside_one_pixel": 0, "gap_filled": 0}
    examples = []
    core_count, added = 0, 0

    def flag(x, y, reason):
        violations[reason] += 1
        if len(examples) < 24:
            examples.append({"x": x, "y": y, "reason": reason})

    for i, (first, second) in enumerate(zip(before.pixels, after.pixels, strict=True)):
        x, y = i % before.width, i // before.width
        if first[3]:
            core_count += 1
            if first != second:
                flag(x, y, "body_changed")
        elif second[3]:
            added += 1
            if not any(before.get_pixel(x+dx, y+dy)[3] for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1))):
                flag(x, y, "outside_one_pixel")
    for x, y in keep_open:
        if after.get_pixel(x, y)[3]:
            flag(x, y, "gap_filled")
    return {
        "passed": bool(core_count and added and not any(violations.values())),
        "body_pixels": core_count, "added_outline_pixels": added,
        "keep_open": [list(p) for p in keep_open],
        "violations": violations, "examples": examples,
        "reason": "empty_body" if not core_count else "no_outline_added" if not added else None,
    }


def _image(frame):
    result = Image.new("RGBA", (frame.width, frame.height))
    result.putdata(frame.pixels)
    return result


_ISOLATED = "#ff9574"
_DIAGONAL = "#66dff2"
_CLUSTER_SAMPLE_LIMIT = 24


def _cluster_view(frame):
    """Detect exact-color singles without confusing texture with transparency."""
    w, h = frame.width, frame.height
    pixels = frame.pixels
    paint = Image.new("RGB", (w, h), INK)
    draw = ImageDraw.Draw(paint)
    counts = {"isolated": 0, "diagonal_only": 0}
    examples = {key: [] for key in counts}

    def matches(x, y, color):
        return 0 <= x < w and 0 <= y < h and pixels[y*w+x] == color

    for i, color in enumerate(pixels):
        if not color[3]:
            continue
        x, y = i % w, i // w
        if any(matches(x+dx, y+dy, color) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            draw.point((x, y), fill="#626575")
            continue
        diagonal = any(matches(x+dx, y+dy, color) for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)))
        key = "diagonal_only" if diagonal else "isolated"
        draw.point((x, y), fill=_DIAGONAL if diagonal else _ISOLATED)
        counts[key] += 1
        if len(examples[key]) < _CLUSTER_SAMPLE_LIMIT:
            examples[key].append({"x": x, "y": y, "rgba": list(color)})
    return paint, {"counts": counts, "examples": examples, "example_limit_per_kind": _CLUSTER_SAMPLE_LIMIT}


def _scene_placements(variants, scene_size, top_left, ground_at):
    """Resolve the same scene placement rule for all rendered frames and revisions."""
    offsets = {}
    width, height = scene_size
    if ground_at is not None:
        gx, gy = ground_at
        if not (0 <= gx < width and 0 <= gy < height):
            raise ValueError("--ground-at must be inside the scene")
    for index, label, frame in variants:
        if ground_at is not None:
            anchors = [record.get("ground_anchor") for record in frame.attachments
                       if record.get("type") == "runtime" and "ground_anchor" in record]
            if len(anchors) != 1:
                raise ValueError(f"--ground-at needs one runtime.ground_anchor for {label.lower()} frame {index}")
            ax, ay = anchors[0]
            if ax != int(ax) or ay != int(ay):
                raise ValueError(f"--ground-at needs a whole-pixel ground anchor for {label.lower()} frame {index}")
            x, y = gx - int(ax), gy - int(ay)
        else:
            x, y = top_left
        if x < 0 or y < 0 or x + frame.width > width or y + frame.height > height:
            option = "--ground-at X Y" if ground_at is not None else "--at X Y"
            raise ValueError(f"The complete sprite canvas must fit in --scene at {option} "
                             f"({label.lower()} frame {index}, canvas top-left {x}, {y})")
        offsets[index, label] = (x, y)
    return offsets


# One quadrant per flag, even at 2x. An occupied pixel can have all three.
_GUIDED_MARKS = {
    "edge_contact": ("Edge", "#ffd368", (0, 0)),
    "isolated_alpha": ("Solo", "#ff947d", (1, 0)),
    "partial_alpha": ("Alpha", "#65dff6", (0, 1)),
}


def _guided_map(sprite, points, zoom):
    base = Image.new("RGB", sprite.size, INK)
    base.paste("#687381", (0, 0, *sprite.size), _shape(sprite))
    base = base.resize((base.width * zoom, base.height * zoom), Image.Resampling.NEAREST)
    mark = ImageDraw.Draw(base)
    seen, overlapping = set(), set()
    for values in points.values():
        overlapping.update(p for p in values if p in seen)
        seen.update(values)
    for code, (_, color, (qx, qy)) in _GUIDED_MARKS.items():
        for px, py in points.get(code, ()):
            chip = zoom // 2 if (px, py) in overlapping else zoom
            x = px * zoom + (zoom - chip) * qx
            y = py * zoom + (zoom - chip) * qy
            mark.rectangle((x, y, x + chip - 1, y + chip - 1), fill=color)
    return base


def _compare_guided_marks(marks, indices):
    comparisons = []
    for i in indices:
        counts = {}
        for code in _GUIDED_MARKS:
            old = set(marks["Previous"].get(i, {}).get(code, ()))
            new = set(marks["Current"].get(i, {}).get(code, ()))
            counts[code] = {"added": len(new - old), "removed": len(old - new), "unchanged": len(old & new)}
        comparisons.append({"frame": i, "counts": counts})
    return comparisons


def select_indices(frames, indices):
    indices = list(range(len(frames))) if indices is None else indices
    if not indices or len(set(indices)) != len(indices) or any(not 0 <= n < len(frames) for n in indices):
        raise ValueError("Provide unique 0-based frame indices within the recipe")
    return indices


def write_preview(frames, output, *, indices=None, previous=None, zoom=4,
                  background=None, edge_only=False, scene_path=None, scene_position=None, ground_at=None, clusters=False, steps=None,
                  mark_changes=False, values=False, stroke_reviews=None, stroke_option=None,
                  reference_path=None, native_shape=False, guided_marks=None,
                  outline_check=False, keep_open=None, require_inner_rim=None):
    """Write native, integer-zoom and silhouette views to a new PNG path."""
    path = Path(output)
    if path.suffix.lower() != ".png":
        raise ValueError("Preview output must be a .png path")
    if stroke_option is not None and (stroke_option < 1 or not stroke_reviews):
        raise ValueError("A stroke option requires stroke review and a positive, 1-based number")
    if not 2 <= zoom <= 8:
        raise ValueError("Preview zoom must be an integer from 2 to 8")
    if background is not None and not re.fullmatch(r"#[0-9a-fA-F]{6}", background):
        raise ValueError("Preview background must be an opaque hex color (#RRGGBB)")
    placement_count = int(scene_position is not None) + int(ground_at is not None)
    if placement_count != (1 if scene_path is not None else 0):
        raise ValueError("--scene and exactly one placement (--at X Y or --ground-at X Y) must be used together")
    if scene_path is not None and background is not None:
        raise ValueError("--scene replaces --background; choose one")
    background = ImageColor.getrgb(background or PAPER)
    indices = select_indices(frames, indices)
    if outline_check and previous is None:
        raise ValueError("--outline-check requires --against with the approved silhouette")
    if outline_check and edge_only:
        raise ValueError("Choose either --outline-check or --edge-only")
    if require_inner_rim and not outline_check:
        raise ValueError("--require-inner-rim requires --outline-check")
    if keep_open and not outline_check:
        raise ValueError("--keep-open requires --outline-check")
    gaps = list(dict.fromkeys(tuple(p) for p in (keep_open or ())))
    if edge_only and previous is None:
        raise ValueError("--edge-only requires --against to establish the original perimeter")
    if mark_changes and previous is None:
        raise ValueError("--mark-changes requires --against to compare pixels")
    if previous is not None and len(previous) != len(frames):
        raise ValueError("Comparison requires the same number of frames")
    if previous is not None and any(
        (frames[n].width, frames[n].height) != (previous[n].width, previous[n].height)
        for n in indices
    ):
        raise ValueError("Compared frames must have the same canvas dimensions")

    for index in indices if gaps else ():
        for x, y in gaps:
            if not previous[index].in_bounds(x, y) or previous[index].get_pixel(x, y)[3]:
                raise ValueError(f"--keep-open {x} {y} must select a transparent pixel in the baseline (frame {index})")

    rims = {index: _required_rims(previous[index], require_inner_rim, index)
            for index in indices} if require_inner_rim else {}

    width = max(frames[n].width for n in indices)
    height = max(frames[n].height for n in indices)
    reference = None
    if reference_path is not None:
        if scene_path is not None:
            raise ValueError("--reference cannot be used with --scene; use --background for both sprites")
        reference = _open_reference(reference_path, zoom)
        width = max(width, reference.width)
        height = max(height, reference.height)
    scene = None
    offsets = {}
    context_width, context_height = width, height
    context_label = "Context" if background != ImageColor.getrgb(PAPER) else "Light"
    if scene_path is not None:
        with Image.open(scene_path, formats=("PNG",)) as source:
            if getattr(source, "is_animated", False):
                raise ValueError("--scene requires a single-frame PNG")
            context_width, context_height = source.size
            variants = [(n, "Current", frames[n]) for n in indices]
            if previous is not None:
                variants += [(n, "Previous", previous[n]) for n in indices]
            offsets = _scene_placements(variants, source.size, scene_position, ground_at)
            if context_width * context_height * zoom * zoom > SUPPORTED_PIXELS:
                raise ValueError("Scene too large for preview; use a smaller native-size crop or reduce --zoom")
            scene = Image.alpha_composite(Image.new("RGBA", source.size, PAPER), source.convert("RGBA"))
        context_label = "Scene"
    selection = parse_step_selection(steps) if steps is not None else None
    columns = (
        ("1X Dark", max(64, width)),
        (f"1X {context_label}", max(76, context_width)),
        (f"{zoom}X Dark", max(64, width * zoom)),
        (f"{zoom}X {context_label}", max(76, context_width * zoom)),
        (f"{zoom}X Shape", max(64, width * zoom)),
    )
    if native_shape:
        columns = (("1X Shape", max(64, width)),) + columns
    if values:
        columns += (("1X Values", max(76, context_width)),
                    (f"{zoom}X Values", max(76, context_width * zoom)))
    if clusters:
        columns += ((f"{zoom}X Clusters", max(136, width * zoom)),)
    if selection:
        columns += ((f"{zoom}X Steps", max(110, width * zoom)),)
    source_width, source_height = 0, 0
    if stroke_reviews:
        source_width = max(r.size[0] for r in stroke_reviews.values() if r is not None)
        source_height = max(r.size[1] for r in stroke_reviews.values() if r is not None)
        columns += ((f"{zoom}X Stroke Steps", max(136, source_width * zoom)),)
        if stroke_option is not None:
            columns += (("1X Original Stroke", max(118, source_width)),
                        ("1X Proposed Stroke", max(118, source_width)),
                        (f"{zoom}X Proposed Moves", max(136, source_width * zoom)))
    guided_marks = guided_marks or {}
    include_guided_map = any(points for frames in guided_marks.values() for points in frames.values())
    if include_guided_map:
        columns += ((f"{zoom}X Review Map", max(158, width * zoom)),)
    if rims:
        columns += ((f"{zoom}X Inner Rims", max(142, width * zoom)),)
    if mark_changes:
        columns += ((f"{zoom}X Changes", max(180, width * zoom)),)
    padding, header, row_label = 10, 26, 18
    row_height = max(height, context_height, source_height) * zoom + row_label + padding
    row_count = len(indices) * (2 if previous is not None else 1) + int(reference is not None)
    size = (sum(w for _, w in columns) + padding * (len(columns) + 1), header + row_count * row_height)
    if size[0] * size[1] > SUPPORTED_PIXELS:
        raise ValueError("Preview too large; select frames with --frame, crop --scene/--reference or reduce --zoom")
    sheet = Image.new("RGB", size, "#161820")
    draw = ImageDraw.Draw(sheet)
    lefts = []
    x = padding
    for label, col_width in columns:
        draw.text((x, 7), label, fill="#dfe4f0")
        lefts.append(x)
        x += col_width + padding

    y = header
    shape_panels = []
    guided_panels = []
    if reference is not None:
        draw.text((padding, y), f"Reference PNG / {reference.width} x {reference.height}", fill="#bcd2f2")
        views = _review_views(reference, _composite(reference, background), zoom, values, native_shape)
        for left, view in zip(lefts[:len(views)], views, strict=True):
            sheet.paste(view, (left, y + row_label))
        if native_shape:
            shape_panels.append({"revision": "reference", "rect": [lefts[0], y + row_label, *reference.size]})
        y += row_height
    comparisons = []
    cluster_reviews = []
    step_reviews = []
    stroke_reports = []
    for index in indices:
        current = _image(frames[index])
        variants = [("Current", current)]
        if previous is not None:
            before = _image(previous[index])
            comparisons.append({"frame": index, **_compare(before, current)})
            if edge_only:
                comparisons[-1]["edge_only"] = _check_edge_only(previous[index], frames[index])
            if outline_check:
                outline = _check_outline_stage(previous[index], frames[index], gaps)
                comparisons[-1]["outline_check"] = outline
                if rims:
                    records, missing_rim = _review_rims(frames[index], rims[index])
                    outline["inner_rims"] = records
                    outline["passed"] = outline["passed"] and all(rim["passed"] for rim in records)
            variants.insert(0, ("Previous", before))
        for label, sprite in variants:
            draw.text((padding, y), f"Frame {index} / {label}", fill="#bcd2f2")
            if scene is None:
                context = _composite(sprite, background)
            else:
                composed = scene.copy()
                composed.alpha_composite(sprite, dest=offsets[index, label])
                context = composed.convert("RGB")
            views = _review_views(sprite, context, zoom, values, native_shape)
            if native_shape:
                shape_panels.append({"frame": index, "revision": label.lower(),
                                     "rect": [lefts[0], y + row_label, *sprite.size]})
            frame = frames[index] if label == "Current" else previous[index]
            if clusters:
                marks, findings = _cluster_view(frame)
                views += (marks.resize((marks.width * zoom, marks.height * zoom), Image.Resampling.NEAREST),)
                cluster_reviews.append({"frame": index, "revision": label.lower(), **findings})
                counts = findings["counts"]
                left = lefts[len(views)-1]
                draw.text((left, y), f"Solo {counts['isolated']}", fill=_ISOLATED)
                draw.text((left + 64, y), f"Diag {counts['diagonal_only']}", fill=_DIAGONAL)
            if selection:
                steps_report = analyze_steps(frame, *selection)
                step_reviews.append({"frame": index, "revision": label.lower(), **steps_report})
                views += (step_overlay(_shape(sprite), steps_report, zoom),)
                status = steps_report["status"]
                notes = {"reselect": "Re-select", "insufficient": "Short span", "flat": "Flat"}
                message = notes.get(status, f"{len(steps_report['findings'])} signals")
                draw.text((lefts[len(views)-1], y), message,
                          fill=_ISOLATED if status == "reselect" else _DIAGONAL)
            if stroke_reviews:
                review = stroke_reviews[label]
                view, reports = review.panel(index, zoom)
                signal_count = sum(len(r["findings"]) for r in reports)
                note = f"{signal_count} signals" if any(r["checked_spans"] for r in reports) else "No long spans"
                options = sum(len(r["suggestions"]) for r in reports)
                if options:
                    note += f" / {options} {'option' if options == 1 else 'options'}"
                if not reports:
                    note = "No eligible strokes"
                draw.text((lefts[len(views)], y), note, fill="#dfe4f0")
                views += (view,)
                row_report = {"frame": index, "revision": label.lower(), "size": list(review.size),
                              "traces": reports}
                if stroke_option is not None:
                    original, proposed, option_report = review.option_images(index, stroke_option)
                    row_report["option_preview"] = option_report
                    left = lefts[len(views)]
                    if original is None:
                        draw.text((left, y), "Option unavailable", fill="#9fa6b8")
                        views += (None, None, None)
                    else:
                        move_map, _ = pixel_change_map(original, proposed)
                        move_map = move_map.resize((move_map.width * zoom, move_map.height * zoom),
                                                   Image.Resampling.NEAREST)
                        context_warnings = option_report.get("context", {}).get("warnings", ())
                        marker = ImageDraw.Draw(move_map)
                        for x, py in {tuple(w["at"]) for w in context_warnings}:
                            sx, sy = x * zoom, py * zoom
                            dot = zoom // 2 - 1
                            marker.rectangle((sx, sy, sx+dot, sy+dot), fill="#f6d46c")
                        views += (_composite(original, INK), _composite(proposed, INK), move_map)
                        draw.text((left, y), f"Op {option_report['op_index']} / option {stroke_option}",
                                  fill="#dfe4f0")
                        move_note = f"{option_report['moved_pixels']} moves"
                        if context_warnings:
                            count = len(context_warnings)
                            move_note += f" / {count} {'warning' if count == 1 else 'warnings'}"
                        draw.text((lefts[len(views)-1], y), move_note,
                                  fill="#f6d46c" if context_warnings else "#dfe4f0")
                stroke_reports.append(row_report)
            if include_guided_map:
                left = lefts[len(views)]
                points = guided_marks.get(label, {}).get(index, {})
                if points:
                    for j, (code, (legend, color, _)) in enumerate(_GUIDED_MARKS.items()):
                        draw.text((left + j * 52, y), f"{legend} {len(points.get(code, ()))}", fill=color)
                else:
                    note = "No pixel flags" if _shape(sprite).getbbox() else "No visible pixels"
                    draw.text((left, y), note, fill="#9fa6b8")
                view = _guided_map(sprite, points, zoom)
                views += (view,)
                guided_panels.append({"frame": index, "revision": label.lower(),
                                      "rect": [left, y + row_label, *view.size]})
            if rims:
                left = lefts[len(views)]
                if label == "Current":
                    rim_view = Image.new("RGB", sprite.size, INK)
                    rim_view.paste("#687381", (0, 0, *sprite.size), _shape(sprite))
                    for point in missing_rim:
                        rim_view.putpixel(point, ImageColor.getrgb(_RIM_COLOR))
                    views += (rim_view.resize((sprite.width * zoom, sprite.height * zoom),
                                              Image.Resampling.NEAREST),)
                    note = f"{len(missing_rim)} missing" if missing_rim else (
                        "Center closed" if any(not r["transparent_center_pixels"] for r in records) else "Rim complete")
                    draw.text((left, y), note, fill=_RIM_COLOR if missing_rim else "#bcd2f2")
                else:
                    views += (None,)
            if mark_changes:
                left = lefts[-1]
                if label == "Current":
                    marks, change_data = pixel_change_map(before, sprite)
                    comparisons[-1]["pixel_changes"] = change_data
                    views += (marks.resize((marks.width * zoom, marks.height * zoom), Image.Resampling.NEAREST),)
                    for i, (kind, sign) in enumerate(zip(CHANGE_COLORS, ("-", "+", "~"), strict=True)):
                        draw.text((left + 60*i, y), f"{sign}{change_data['counts'][kind]}", fill=CHANGE_COLORS[kind])
                else:
                    draw.text((left, y + row_label), "See comparison below", fill="#9fa6b8")
                    views += (None,)
            for left, view in zip(lefts, views, strict=True):
                if view is not None:
                    sheet.paste(view, (left, y + row_label))
            y += row_height

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as destination:
        sheet.save(destination, format="PNG")
    result = {"status": "preview_only", "visual_review": "pending", "approved": False,
              "artifact": str(path.resolve()), "frames": indices, "zoom": zoom, "comparisons": comparisons}
    if native_shape:
        result["native_shape_panels"] = shape_panels
    if include_guided_map:
        result["review_map"] = {
            "coordinate_space": "rendered_frame_pixels",
            "zoom": zoom,
            "legend": {code: {"label": label, "color": color, "quadrant": list(pos)}
                       for code, (label, color, pos) in _GUIDED_MARKS.items()},
            "panels": guided_panels,
        }
        if "Previous" in guided_marks:
            result["review_map"]["coordinate_changes"] = _compare_guided_marks(guided_marks, indices)
    if reference is not None:
        bounds = reference.getchannel("A").getbbox()
        result["reference"] = {"size": list(reference.size),
                               "alpha_bounds": list(bounds) if bounds is not None else None,
                               "mode": "visual_only"}
    if scene is not None:
        result["scene"] = {"size": list(scene.size)}
        if ground_at is None:
            result["scene"]["sprite_top_left"] = list(scene_position)
        else:
            result["scene"]["ground_at"] = list(ground_at)
            result["scene"]["placements"] = [
                {"frame": index, "revision": label.lower(), "sprite_top_left": list(offsets[index, label])}
                for index in indices for label in (("Previous", "Current") if previous is not None else ("Current",))
            ]
    if values:
        result["values"] = {"metric": "relative luminance (sRGB, D65)",
                            "context": context_label.lower(), "scales": [1, zoom]}
    if clusters:
        result["clusters"] = cluster_reviews
    if selection:
        result["steps"] = step_reviews
    if stroke_reviews:
        result["stroke_steps"] = {
            "coordinates": "drawing_stage",
            "frames": stroke_reports,
            "next_step": "Preview one suggestion with --stroke-option N before editing. "
                         "Check context warnings. If it helps, edit the stroke on a recipe copy, then compare with "
                         "--stroke-steps --against ORIGINAL --mark-changes and inspect the result at 1X. "
                         "With no suggestion, judge the flagged area visually and keep deliberate corners.",
        }
        if stroke_option is not None:
            result["stroke_steps"]["option_scope"] = "isolated_stroke_drawing_stage"
    if outline_check:
        result["outline_check_passed"] = all(row["outline_check"]["passed"] for row in comparisons)
    if edge_only:
        result["edge_only_passed"] = all(item["edge_only"]["passed"] for item in comparisons)
    return result
