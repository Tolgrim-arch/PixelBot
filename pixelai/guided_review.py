"""Read-only next steps for visual review, not a recognizer or an approval gate."""

from pixelai.animation_contract import clips_by_index, durations_ms
from pixelai.animation_qa import clips_from_render, render_settings, report_for_clips


PROFILES = ("item", "character", "tileset", "animation")
# IDs are stable so a client can track steps without parsing prose.
OUTLINE = ("outline", "Inspect the outline over both backgrounds at 1X. "
           "Keep light-to-dark contour transitions gradual with nearby palette tones.")
STEPS = {
    "item": (
        ("silhouette", "Name the object from 1X Shape without reading its label. "
         "Check the named cue before adding texture: e.g. a key's bow hole and bit or a bulb's screw base."),
        ("materials", "Judge the main material at 1X. Keep the largest color clusters readable before adding accents."),
        OUTLINE,
    ),
    "character": (
        ("silhouette", "At 1X check head, torso, limb separation, facing and the silhouette cue before polishing."),
        ("equipment", "Check that held equipment meets the hand and is distinct from the body at 1X."),
        ("ground", "Check stance and scale on a real scene with --scene and --ground-at when an anchor is available."),
        OUTLINE,
    ),
    "tileset": (
        ("structure", "Identify the terrain and transition direction before adding texture variations."),
        ("seams", "Render a PNG and run tilecheck --center-seams for a repeatable tile. "
         "For a Wang16 atlas, use --mode wang16 --tile-size N --focus 8 --focus-by span."),
        ("repeat", "Check the seams at 1X, then the mosaic for visible repetition. "
         "Do not require opposite edge colors to match exactly."),
    ),
    "animation": (
        ("key_poses", "Check anticipation, contact and recovery at 1X before adding more frames."),
        ("playback", "Play a native GIF; judge the last-to-first cut only for clips authored as loops."),
        ("anchors", "When motion depends on foot plants or equipment, declare sockets and use "
         "animation-check --rules with the exported manifest. The preview does not infer contacts."),
    ),
}

FINDINGS = {
    "empty": (
        "The frame has no visible pixels.",
        "Check layer positions and alpha. Keep a blank only if this frame is deliberately empty.",
        "Rerun the preview on this frame and check 1X Shape.",
    ),
    "edge_contact": (
        "Visible pixels touch the canvas edge; this is contact, not proof of clipping.",
        "If the item is meant to be fully visible, check the named edges and refit the outline on the native grid.",
        "Compare at equal native size with --against and --mark-changes; make sure the identifying feature survives.",
    ),
    "isolated_alpha": (
        "Occupied pixels have no occupied neighbor even on the diagonals.",
        "Keep intentional glints and particles. Reconnect or remove a point only if it is an unintended gap or speck.",
        "Inspect the coordinates in 1X Shape and compare again with --against --mark-changes.",
    ),
    "partial_alpha": (
        "Some occupied pixels have intermediate alpha.",
        "If the material is intended to be opaque, check these points for smoothing. Keep deliberate transparency.",
        "Check both backgrounds at 1X and rerun the preview after editing a copy.",
    ),
}

ANIMATION_ACTIONS = {
    "empty_frame": ("Check whether the fade or blank was intended.", "Preview the indicated frame and both adjacent poses."),
    "duration_missing": ("Supply a positive duration for the frame.", "Recheck playback at the intended speed."),
    "partial_alpha": ("Check whether the sprite uses intentional translucency.", "Review at 1X on both backgrounds."),
    "duplicate_frame": ("If the hold is deliberate, put its duration on one frame.", "Re-export and compare total clip duration."),
    "timing_spike": ("Review this hold against the frames before and after it.", "Play the whole clip at native resolution."),
    "border_pop": ("Check the named canvas edges in this pose before adjusting the silhouette.", "Preview this pose and its neighbors at 1X."),
    "stray_pixel": ("Check the listed points for intentional sparks or detached details.", "Compare the corrected pose at 1X with --against --mark-changes."),
    "silhouette_pop": ("Compare this pose to its neighbors and keep intentional impact or smear frames.", "Play back the revised clip at 1X."),
    "palette_flicker": ("Check whether the sudden color change is a planned flash.", "Review the neighboring poses over both backgrounds."),
    "rough_loop_seam": ("Compare the last pose to the first; bridge them only if the jump is unintended.", "Replay the loop twice at 1X."),
}


def preview_indices(profile, explicit, total):
    if explicit is not None or profile is None or total <= 5:
        return explicit
    # Range of poses rather than an enormous contact sheet. Findings can specify
    # other frame indices; explicit --frame always takes precedence.
    return [0, (total - 1) // 4, (total - 1) // 2, (total - 1) * 3 // 4, total - 1]


def _shape_checks(frame, index):
    w, h = frame.width, frame.height
    visible = [(i % w, i // w) for i, pixel in enumerate(frame.pixels) if pixel[3]]
    measurements = {"frame": index, "size": [w, h], "visible_pixels": len(visible), "bounds": None, "colors": 0}
    if not visible:
        return measurements, [_finding("empty", index, ())], {}
    points = set(visible)
    xs, ys = zip(*visible)
    measurements["bounds"] = [min(xs), min(ys), max(xs)+1, max(ys)+1]
    measurements["colors"] = len({pixel for pixel in frame.pixels if pixel[3]})
    edge = [(x, y) for x, y in visible if x in (0, w-1) or y in (0, h-1)]
    isolated = [(x, y) for x, y in visible if not any(
        (x+dx, y+dy) in points for dx, dy in NEIGHBORS
    )]
    partial = [(x, y) for x, y in visible if frame.pixels[y*w+x][3] < 255]
    marks = {code: values for code, values in (
        ("edge_contact", edge), ("isolated_alpha", isolated), ("partial_alpha", partial),
    ) if values}
    issues = [_finding(code, index, values) for code, values in marks.items()]
    if edge:
        issues[0]["edges"] = [label for label, hit in (
            ("left", min(xs) == 0), ("right", max(xs) == w-1),
            ("top", min(ys) == 0), ("bottom", max(ys) == h-1),
        ) if hit]
    return measurements, issues, marks


NEIGHBORS = tuple((dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)
EXAMPLE_LIMIT = 12


def _finding(code, frame, points):
    message, revise, verify = FINDINGS[code]
    return {"code": code, "frame": frame, "count": len(points), "points": [list(p) for p in points[:EXAMPLE_LIMIT]],
            "message": message, "revise": revise, "verify": verify}


def report(profile, frames, indices, spec, *, cue=None, marks=None):
    result = {
        "profile": profile, "status": "needs_visual_review", "automatic_approval": False,
        "reviewed_frames": indices,
        "checklist": [{"id": key, "status": "manual", "inspect": note} for key, note in STEPS[profile]],
        "findings": [],
    }
    if cue:
        result["recognition_cue"] = cue
    if profile in ("item", "character"):
        result["construction_workflow"] = sprite_construction_workflow()
        checks = [_shape_checks(frames[i], i) for i in indices]
        result["frames"] = [measurement for measurement, _, _ in checks]
        result["findings"] = [f for _, findings, _ in checks for f in findings]
        if marks is not None:
            marks.update({m["frame"]: points for m, _, points in checks})
    elif profile == "animation":
        fps = int(spec.get("fps", 8))
        timings = durations_ms(len(frames), fps, spec.get("durations_ms"))
        clips = clips_by_index(len(frames), spec.get("clips"))
        kind, ignored, _ = render_settings(spec)
        analysis = report_for_clips("rendered recipe", clips_from_render(frames, timings, clips),
                                    profile=kind, ignore=ignored)
        result["animation_profile"] = kind
        result["frames_analyzed"] = len(frames)
        result["clips"] = analysis["clips"]
        for issue in analysis["issues"]:
            revise, verify = ANIMATION_ACTIONS[issue["code"]]
            result["findings"].append({**issue, "frame": int(issue["frame_id"]), "revise": revise, "verify": verify})
    return result


def sprite_construction_workflow():
    """Ordered authoring stages; context still determines which openings need ink."""
    return {
        "schema_version": 1,
        "id": "silhouette_outline_details",
        "stages": [
            {"id": "silhouette",
             "instruction": "Block the body with one flat fill at native size, with no outline. "
                            "Confirm the identifying shape and openings at 1X before moving on."},
            {"id": "outline",
             "instruction": "Add the outer outline and, where the shape calls for it, the inner rims. "
                            "Do not replace the body pixels or close the defining gaps.",
             "check": ["--against", "SILHOUETTE.json", "--outline-check"],
             "protect_opening": ["--keep-open", "X", "Y"],
             "require_inner_rim": ["--require-inner-rim", "X", "Y"]},
            {"id": "details",
             "instruction": "Add material, light, shadow and accents only after the outline reads at 1X. "
                            "Compare the result with the outlined draft so details do not obscure the form."},
        ],
    }


def pixel_review_workflow(preview):
    """Describe the manual repair loop without recording or inferring a verdict."""
    comparison_ready = bool(preview["comparisons"])
    return {
        "schema_version": 1,
        "id": "pixel_fault_review",
        "scope": "item_and_character",
        "next": "inspect_native",
        "automatic_edits": False,
        "steps": [
            {"id": "detect", "actor": "pixelbot", "status": "complete",
             "instruction": "Preserve the original recipe and generate the 1X views and, if needed, the Review Map."},
            {"id": "inspect_native", "actor": "reviewer", "status": "pending",
             "instruction": "Check the recognition cue, 1X Shape and both backgrounds before using the map to locate a flag."},
            {"id": "classify", "actor": "reviewer", "status": "pending",
             "instruction": "Classify each relevant flag by frame and native coordinate; a flag is not a defect.",
             "outcomes": [
                 {"id": "defect", "next": "repair_copy"},
                 {"id": "intentional", "next": "verify", "instruction": "Keep the pixel and record the reason."},
                 {"id": "uncertain", "next": "inspect_native",
                  "instruction": "Get better context or a reference; leave the original unchanged."},
             ]},
            {"id": "repair_copy", "actor": "reviewer", "status": "conditional",
             "instruction": "Edit only demonstrated defects in a separate recipe; keep unrelated details and scale fixed."},
            {"id": "verify", "actor": "reviewer", "status": "pending",
             "instruction": "If edited, compare with --against ORIGINAL --mark-changes. Check the repaired region "
                            "and preserved details at 1X. A vanished or moved flag alone does not prove a repair.",
             "comparison_ready": comparison_ready},
        ],
    }


def tile_steps(report):
    mode = report["mode"]
    checks = [{
        "id": "visual_continuity", "status": "manual",
        "inspect": "Inspect the mosaic at 1X before editing individual edge colors.",
        "image": "mosaic.png",
    }]
    if "centered_seams" in report:
        checks.append({"id": "centered_seams", "status": "manual", "image": report["centered_seams"]["image"],
                       "inspect": "Look for interrupted shapes across the central cross, not just different edge colors."})
    for pair in report.get("focus", {}).get("ranked_pairs", []):
        trace = pair["source_trace"]
        checks.append({
            "id": "seam_candidate", "status": "manual", "image": report["focus"]["image"],
            "axis": pair["axis"], "tiles_col_row": trace["tiles_col_row"],
            "peak_points": trace["peak_points"],
            "longest_span": pair.get("span_profile", {}).get("longest_span"),
            "span_edge_rect_pairs": trace.get("span_edge_rect_pairs", []),
            "inspect": "Check this exact pair at 1X and use zoom to trace the material crossing.",
            "revise": "Adjust the structure only if the pattern is visibly interrupted; keep deliberate transitions.",
            "verify": f"Rerun tilecheck in {mode} mode with the same settings on a copy and compare this pair.",
        })
    return checks
