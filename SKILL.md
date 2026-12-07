---
name: pixelai-tools
description: Generate deterministic pixel art sprites, isometric buildings, 16-tile autotiles, 4-direction character rigs, spritesheets, GIFs, and Godot 4 SpriteFrames (.tres) from the CLI. Use whenever asked to create pixel art, game sprites, tilesets, or animations.
---

# pixelai-tools Skill

## Managed autonomous production

For a managed production request, initialize a project and follow
`pixelai workflow next PROJECT --json` until it requests the next action.
Use the returned stage requirements and project-relative evidence paths.
Never replace required image evidence with a written claim. Construction
verifies fresh native PNG and atlas sources pixel-for-pixel, including atlas
timing and clip definitions; provide manifest evidence for atlas construction.
GIF previews are checked after palette conversion and timing quantization.
Use separate contexts for artistic and contextual review. A score below 3/4
requires repair; do not improve the score without changing or disproving the
reported defect. Review pivot, collision, sorting, direction, transition,
background, scale, gameplay state and seamless-tile requirements where applicable.
The experimental workflow cannot grant production approval yet. Report its
blocked state honestly and preserve the project for resumption.

Review tasks return role-specific `review_packet` data. Supply that packet's
`packet_id`, all generated view paths in `inspected_views` and each view's
path/hash in `evidence`. Inspect every native and 4x frame. The generated
packet deliberately excludes author arguments and the other reviewer's scores.
Packet coverage is a completeness check, not authenticated host observation.

Use `assembly` for named parented parts and structural edits. Use `diversity`
to compare individual silhouettes, recognizing legitimate shared shapes.
Specify `durations_ms` and named `clips` for holds and distinct actions;
identical frames can be intentional pauses.

## Guided review before polishing

Before outlining, build and inspect a **flat, unoutlined silhouette at 1X** on the final native grid. A thin tooth, hook or tip must have a visible body pixel of its own; do not represent it only with two outline pixels. Reserve space for the border and the gaps. When a hole needs an inner rim, leave room for it in the unoutlined shape; verify the opening still reads at 1X. Use `--require-inner-rim X Y` to audit a selected enclosed opening; use `--keep-open` for open notches. Add a 1px outline to the transparent pixels around that body, then add material and detail. Use `workflow preview --against SILHOUETTE --outline-check --keep-open X Y` to check the outline-only pass.


For item and character flags, follow the [pixel fault review workflow](docs/reconocimiento-de-fallos.md): detect, inspect at 1X, classify, repair only a copy, then verify. Record intentional flags instead of deleting them to clear the report.

- Items: run `pixelai workflow preview draft.json --profile item --cue "short threaded base" -o draft-review.png`. Open **1X Shape** first. If the object is not recognizable without its name, change the shape before spending time on shading. Then inspect both native background views.
- Characters: select `--profile character` to review facing, limb separation, equipment attachment and stance. Use a real scene with `--scene` and `--ground-at` when available.
- Animation: select `--profile animation` for named-clip findings. Use the reported recipe `frame` with `--frame` to inspect it. For foot plants or attachment paths, declare sockets and run `animation-check --rules`.
- Tiles: select `--profile tileset` for the tile workflow; use `tilecheck` for actual atlas seam diagnostics and its coordinate-based `review_steps`. References: run `workflow reference` and verify the native grid before palette cleanup or extraction.
- Findings give a place to look and a way to verify a proposed edit. Use **Review Map** to locate edge, isolated-pixel and alpha flags without marking the artwork. Never infer recognition or approval from an empty findings list. Keep deliberate accents, and compare revisions at native size with `--against` and `--mark-changes`.

## Fresh generation and acceptance
- For a new asset, write a new spec with `"fresh": true`; validate and render with `--fresh`. Do not import an old PNG, inherit an old spec, or copy a rejected design into a new deliverable. Existing files are references only unless the user requests editing an accepted asset.
- Use a new explicit seed for a requested variation and compare silhouettes, not just colors. Keep rejected work separate and never present it as a new result.
- Render UI at its final native `w`/`h`; preserve corner and border pixel thickness. A small panel stretched across a large container is a failed result.
- For top-down humans and creatures, generate and inspect all four views (down/up/left/right), including action poses. A mirrored side view does not supply a front or back view.
- Inspect actual pixels at native size and integer zoom. Tests verify contracts, not artistic excellence. Check material readability, silhouette, anatomy, clipping, transparent shadows, and fruit detail before claiming success.
- This is a deterministic renderer, not a trained image model. Improve generators and regression tests when outputs fail; never imply that changing code trains model weights.
- `pixelai inspect` is diagnostic only. Commercial claims require `pixelai qa <image> --template <review.json>`, inspection at 1x and integer zoom by a reviewer other than the generator, a named professional comparison source, explicit delivery contract, and evidence for all eleven criteria. Record the result with `--catalog <catalog.json> --record`. Exit codes are 0 approved, 1 rejected, 2 needs review.
- Any failed criterion rejects the candidate. Preserve rejected specs/images for root-cause comparison and improve the shared engine before rerendering; a rename, metadata edit, or transparent padding cannot turn rejected pixels into a new asset.

## Quick Start for AI Agents

For review handoff, use `workflow preview --bundle DIR` and pass both files together; check them with `workflow verify-preview DIR --json`. Integrity is not approval.

Discover commands from the installed binary before choosing flags: `pixelai commands --json` lists command groups; `pixelai commands workflow preview --json` exposes the exact inputs, choices, defaults and mutually exclusive flags for preview. Use an argument array rather than a shell string. For calls that accept `--json`, read successful results from stdout and errors from stderr; an invalid invocation exits 2. See [the agent CLI guide](docs/cli-para-agentes.md) for examples.

1. Run `python -m pixelai.cli guide` to view the full JSON DSL and palette keys (`cozy24`, `endesga32`, `sweetie16`, `pico8`, `gameboy`).
2. Render a sprite or animation in a single CLI call via stdin (`-`):
   ```powershell
   python -m pixelai.cli render - -o output.png
   ```

## Aesthetic Standard (Mandatory)
- **Default (`style: "ext_outline"`):** **Lineless Interior + 1px External Outline**. Internal surfaces use pure color planes, specular bevels (`bevel: true`), eave/ground shadows, and recessed depth (`recessed: true`) with **zero internal dark outlines**, wrapped in a 1px external silhouette outline.
- **Pure Lineless (`--lineless` or `"style": "lineless"`):** Zero internal or external outlines.
- **Forbidden:** Never use dark internal outlines.

## Key Capabilities
- **Top-Down 3/4 Cozy Architecture (`building`):** `{"op": "building", "x": 12, "y": 14, "w": 104, "h": 98, "roof_style": "gable|pitched|barn", "wall_color": "cream", "roof_color": "roof", "timber_frame": true, "chimney": true, "smoke": true}` — generates complete farmhouses, cottages, or barns with shingle roofs, gable dormers, timber framing, shutters, flowerboxes, and chimney smoke in 1 op.
- **Isometric 3D Architecture (with Per-Pixel Z-Buffer):** `iso_structure` (per-pixel Z-buffering + depth sorting by `gx + gy, gz`), `iso_box`, `iso_roof` (`pyramid`, `gable_left`, `gable_right`), `iso_wall_rect` (`arch: true`, `recessed: true`).
- **Ortho Bevels & Procedural Textures:** `rect` supports `"bevel": true` and `"recessed": true`; `scatter` supports `"pattern": "noise|brick|shingle|cobble|wood|grass"` with deterministic `density` and `seed`.
- **Organic Primitives, SDF Metaballs & Flow FX:** `ellipse` (`rx`, `ry`), `bezier` (`points`, `thickness`), `solid` (smooth-min SDF metaball union of capsules/ellipsoids with normal-mapped shading & optional `inflate`), `flame`/`smoke` (deterministic FBM + warp organic effects), and looping `particles` (`smoke`, `leaves`, `rain`, `sparks`).
- **Spine Deformation, Full-Body Spine Rig & 2-Bone IK:** `spine_rig` (full-body Spine + 2-bone IK animated biped with guaranteed forward walk/run/idle/attack gait, anatomical knee/elbow bends, depth-darkened far limbs, and strict back-to-front Z-order — use this instead of manual limb trigonometry), `bend` (inverse-bilinear strip deformation along explicit `pose` or auto-animated `wave`), and `ik_limb` (2-bone analytical IK limb).
- **Band-Edge Bayer 4×4 Dithering & Post-Processing:** `band_gradient` (flat color bands with Bayer 4×4 dithering only along band edges, plus `hue_ramp`), `dither` (`mode: "bayer4"`), and post-processing filters `cleanup` (removes orphan/stray pixels while preserving high-contrast eyes), `pixel_perfect` (removes 1px L-step corners), and `rim_light` (brightens light-facing edges before `outline`/`selout`).
- **Keyframe Tweening & Multi-Layer Export:** Automatic interpolation via `"keyframes": [{"steps": 4, "ops": [...]}]` and separate layer export via `"layers": [...]` + `--layers-dir <dir>`.
- **Auto-Tilesets (16-tile Wang Bitmask):** `{"op": "autotile", "tile_size": 16, "inner": "water", "outer": "grass", "lip": "soil_d"}`
- **4-Direction Character & Cozy Creature Rigs:**
  - `{"op": "char_rig", "size": 16, "dir": "down|up|left|right", "pose": "idle|walk|work", "frame": 0..3}`
  - `{"op": "animal_rig", "species": "chicken", "dir": "down|up|left|right", "pose": "walk|peck|nest|sleep|surprised|happy|sad|angry|sick"}`
  - `{"op": "emote", "x": 18, "y": 2, "kind": "heart|angry|sweat|zzz|exclamation|sick", "outline": false}`
  - Universal silhouette masks: `"inside": true` (clips internal shading to opaque silhouette) and `"outline": false` (excludes floating emotes/particles/shadows from external outline).
- **Isometric & Ortho Tilemaps:** `{"op": "tilemap", "mode": "iso|ortho", "tile_w": 16, "tile_h": 16, "rows": [...]}`
- **Exporters, Showcase & Introspection:** `.png` (with embedded `pixelai_spec` metadata), `.gif` (`--fps`), Spritesheet + JSON (`--sheet --meta`), Godot 4 `.tres` (`--godot`), Itch.io Showcase (`pixelai showcase <dir> -o showcase.png --scale 4`), `pixelai extract <img.png>`, and multi-frame `pixelai inspect <img.png|anim.gif> --ascii --all-frames --ruler ruler.png` (reports `edge_quality` nubs/strips/holes and exports a numbered coordinate grid).
- **Direct CLI Pipelines for AI Agents:**
  - `pixelai normalize <upscaled_or_blurry.png> -o native.png --overlay grid.png --extract-palette pal.json --dark-stroke --color-mode median --json` (recover true 1:1 native pixel art from upscaled, blurry, JPEG-compressed, Pinterest, or AI-generated pixel-art images via multi-detector grid consensus, adaptive gradient cut-snapping, center-weighted structural voting, and un-quantized color recovery; also extracts the native palette JSON so agents can recreate a reference's exact style and supports batch folders).
  - `pixelai pixelate <ref.png|sheet.jfif> -o out.png --remove-bg --bg-tol 32 --trim --pad 2 --width <native_w> --mode --palette endesga32 --no-dither --cleanup --pixel-perfect --outline "#181425"` (standard image-to-clean-pixel-art restoration pipeline: auto-removes solid or 2-color checkerboard backgrounds, downscales to native 1x via `--mode`, quantizes to a curated palette, cleans mixels/jaggies, and adds a 1px external outline; always inspect the input first to pick the right native width for single sprites vs. multi-icon sheets, and verify the output visually at 1x and 3x-4x zoom).
  - `pixelai rig <sprite.png> --rig rig.json --poses poses.json -o walk.gif --sheet walk_sheet.png --pack walk_pack.png --fps 10` (2D bone rig with owner-map inspection, 2-bone IK targets in poses, and direct multi-frame GIF/sheet/pack export).
  - `pixelai bend <sprite.png> --rest spine.json -o wave.gif --frames 8 --amp 3 --wavelength 20` (spine polyline deformation & wave animation).
  - `pixelai palette ramp --hue 110 -n 5 -o swatch.png --dither-strip --save-json ramp.json` (hue-shifted ramps with banded-dither gradient preview and JSON export).
  - `pixelai palette swap <sprite.png|anim.gif> -o variant.png --hue-shift 120` (recolor PNG sprites or animated GIFs via `--map`, `--hue-shift`, `--palette`, or `--palette-file`).
  - `pixelai vfx <gem|hellfire|fire-breath|nova-smoke|beams|flame|smoke|flow> -o fx.gif --frames 12` (procedural VFX & faceted gems directly from CLI).
  - `pixelai parallax --layer sky.png:0.25 --layer hills.png:0.75 --layer fg.png:1.5 --frames 16 --scale 2 -o bg.gif` (seamless multi-layer parallax scrolling GIFs and spritesheets with smooth sub-pixel upscaled motion).
  - `pixelai composite --layer bg.png --layer fx.gif:align=center --layer hero.png:align=bottom-center -o scene.gif` (stack and alpha-blend PNG and animated GIF layers back-to-front with offsets, alignment, opacity, and flips).
  - `pixelai stack <ortho|carve|bake|view|rig>` (volumetric fake-3D sprite stacking: generate or carve 4-view orthographic sheets into voxel slice strips with `--round`, `--bevel`, `--normals`, `--emissive`, `--materials`, QA check sheets, 16-direction game spritesheets, turntable GIFs, multi-part articulated rigs with `--from-manifest` and depth-buffered `--bake`, and self-contained HTML5 interactive viewers — see `skills/pixelai-sprite-stack/SKILL.md`).
  - `pixelai grid read <img.png> --region x,y,w,h --save-palette pal.json` & `pixelai grid patch <img.png> -o out.png --region x,y,w,h --palette-file pal.json --stdin` (surgical pixel-level reading and patching via palette-mapped character grids without regenerating the entire asset).
  - `pixelai knowledge list|get|search <topic_or_query>` (on-demand pixel-art craft rules, size budgets, animation timing, material rendering, and generated-art tells checklist).
  - `pixelai palette list|search <query>` (browse and search 14+ built-in curated palettes such as `cozy24`, `endesga32`, `sweetie16`, `dawnbringer16`, `dungeon16`, `cyberpunk16`, `autumn16`, `resurrect64`, `slso8`, `oil6`, `nyx8`).
  - For flat four-color side-view RPG characters, use `"palette": "retro_rpg24"` with `ink` and three named fills per sprite. Reassign colors by material instead of mapping to nearest RGB. See [the RPG palette guide](docs/paleta-rpg-retro.md).
  - `pixelai text "TITLE" -o title.png --font 5x7|3x5 --color #fff5e4 --outline #21181b --shadow #140c1c --scale 3` (crisp pixel-perfect bitmap typography for UI labels, signs, and itch.io showcase banners).
  - `pixelai ab compare <old.png> <new.png> -o ab.png --blind --key ab.key.json` & `pixelai ab reveal ab.key.json --pick A|B` (blind A/B visual comparison to prevent silent regressions during iterative edits).
  - `pixelai doctor` & `pixelai install <claude|codex|gemini|cursor>` (verify environment health and install `SKILL.md`, role playbooks in `.agents/roles/`, and the once-per-session inspection reminder hook in `.agents/hooks/inspect_nudge.py`).
  - `surface` op (`mode: "fbm|voronoi|ridges|dunes|water|terrace|rock"`, optional `ao` ambient occlusion and `top_colors` for moss/snow/foam).

