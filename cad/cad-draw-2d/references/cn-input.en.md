# CN-M Fields and Execution Boundaries

[简体中文](cn-input.md) · [CN-M](profiles-en/CN-M.md) · [All profiles](index.md)

Enabled only when `project.profile` is `CN-M`. Both skills use the same prechecker. The scripts do not request network or AI services. Run `python scripts/project.py CN-M --lang en` to read the core source index, and run `python scripts/project.py job.json` to view active_sources, layout, errors, and review for the current task. The table below explains which fields the program reads, and unverified design values must not be entered directly into the examples.

## Basic Fields

First fill in the project according to [Handoff Fields](manual.en.md). All entity coordinates uniformly use unit, and length fields marked _mm are in millimeters. Hole pattern centers, section paths, and frame origins use source coordinates. standards lists the selected standards, and the program prompts for the standard numbers to verify according to the applicable scenario. Do not add contract terms on your own when a basis is missing.

The optional object `project.cn` contains the following fields. Do not place these fields at the root level.

| Field | Allowed values and verification |
|---|---|
| kind | study is a local trial sketch, part is a part, and assembly is an assembly. The latter two prompt a check of the title block and revision |
| name, drawing_number, revision | Name, drawing number, and revision are all strings, and a pending-review prompt is issued when any is missing. Give positive integers for sheet_index and sheets together |
| frame | A review frame is generated only when explicitly specified, for example `{"origin":[0,0],"orientation":"landscape"}`. Use portrait for vertical sheets. It is calculated from sheet, binding, and scale, reserving a 168×40 mm review block in the lower-right corner. This size is a value chosen by the program. It must not replace a customer-approved title block |
| positions | Declares only the basic relative projection positions of multiple views, for example `{"left":"right","top":"below"}`. projection and left_view are in project. confirmed_projection may be set to true when there is explicit evidence for third-angle projection |
| basis_date | Only for historical review of frozen revisions, in YYYY-MM-DD format. The edition prompt is retained. Declaring a registered withdrawn edition for a new drawing is blocked |
| sections | Each item contains id, parent, and kind. kind is one of full, half, local, offset, aligned, removed, or revolved. offset/ aligned specify direction and a path point list. A stepped path alternates between cutting segments and plane-transition segments, and connecting segments are not treated as part edges. Aligned sections also give method as rotate or unfold. half or local may give separator. Setting hatch_void, or show_transition for a stepped section, to true by mistake is blocked |
| details / breaks | Each item gives id and parent. Detail views also give center, radius, and scale. Break views fill in full_mm and dimension_mm respectively. A missing full length requires supporting evidence. Check the declarations and do not back-derive them from existing drawings |
| fits | Each item gives nominal_mm and basis, and provides hole, shaft, pair, or upper_mm and lower_mm as needed. Only the case format of common designations, the inputs, and the deviation order are checked, and no deviation tables are generated |
| datums / gdt | datums is a list of defined datum labels. Each gdt item gives target, kind, value_mm, basis, and datums. Supported kinds are straightness, flatness, roundness, cylindricity, parallelism, perpendicularity, angularity, runout, total_runout, coaxiality, symmetry, position, line_profile, and surface_profile. Specific conditions for position and profile are verified separately |
| threads / gears | Each threads item gives designation, and blind holes also give blind, thread_mm, and drill_mm. Each gears item gives type, module_mm, teeth, and pressure_deg. spur may give pitch_diameter_mm and the pitch circle pitch_entity. Only spur gears are checked against m×z |
| features | Selecting bearing, weld, spline (spline connection), spring, seal, profile (profile tolerance), or isometric triggers the corresponding basis prompts. Disciplines not covered are listed separately for edition selection and review |
| bom / balloons | Each BOM item contains string item, string part, and positive integer qty. balloons is a list of item number strings. Balloons may point to the same part repeatedly but cannot reference nonexistent item numbers |

## Entity Cross-Checks

When a complete job is given, use the following project fields. In standalone planning without entities, only the plan fields are checked. Objects such as views, breaks, dimension chains, fits, assemblies, and tolerances are declared verification data, and the built-in scripts do not use them to automatically derive geometry or generate multiple views, native GD&T symbols, or complete formal assembly tables.

- `role_map` maps customer layer names to standard-purpose layers. Customer layers must also be defined in the root-level layers. Presets are outline, fine, center, short_axis, hidden, phantom, cut, dim, text, hatch, and frame. Custom layers inherit the lineweight and linetype of their standard purpose. Color differences are pending review. Automatic short-line simplification applies only to standalone lines on the default center layer.
- `dimension_refs` maps diameter dimension IDs to source circle IDs. Both center and radius must match. When not explicitly associated, isolated or coincident circles prompt a review. `leaders_mm` specifies, per diameter dimension ID, the paper distance beyond the radius along the leader direction.
- `patterns` gives ids, count, center, diameter_mm, pcd_mm, and uniform for each item. Adjacent indexing angles are checked only when uniform is true. A dimension may be attached as the diameter dimension of a representative hole and associated with one hole of this pattern in dimension_refs. The program generates the quantity prefix from count and keeps a measurement placeholder. The first-hole phase, extra unlisted holes, and depth are not currently verified. Set up separate checks as needed.
- `chain` gives a list of dimension IDs for segments and a total dimension ID for each item. It is used only for linear dimension chains that add in the same direction. reference may designate one of them as a reference dimension. The program checks only the values and reference-attribute declarations of the specified chains.
- hatch entities may add islands, as point lists of multiple mutually disjoint simple polygons lying entirely inside the closed outer loop. They cannot be used for touching, overlapping, or nested holes. pitch is the spacing in source coordinates. `parts` maps hatch IDs to owning part IDs, and `adjacent` declares, by pairs of hatch IDs, metal parts that are explicitly adjacent. Direction and spacing are checked within the same part, and adjacent parts with the same direction and the same spacing raise an error. Without declarations of cavity locations, the program cannot determine missing holes on its own.

## Processing Results

| Result or code | Next step |
|---|---|
| BLOCKED, CN_LINE_STYLE, FRAME, CN_OFFSET_PATH | Correct the explicit contradiction and retain the source. Do not generate result files yet |
| CN_DIAMETER_LINK, CN_HOLE_…, CN_GEAR_…, CN_HATCH_… | Verify entity IDs, association scope, and true millimeter values. Do not change expected values to measured values to clear errors |
| REVIEW, CHECK_SOURCE, CN_…BASIS, CN_WITHDRAWN | Check the approved edition, original text, template, or feature definition. Do not mark REVIEW as issued |
| PRECHECK_ONLY | The currently declared inputs pass screening. Geometry still requires verification on the drawing side |
| DIFFERENCE, CN_TITLE_KEEP_OUT, CN_OUTSIDE_FRAME | Readback mismatch or drawing content out of bounds. Locate the object, correct the layout, and save as a new version |
| ROUNDTRIP_OK | Only the implemented file checks match. Dimension text avoidance, linetype phase, symbol fonts, the formal title block, and final printing still require verification |
