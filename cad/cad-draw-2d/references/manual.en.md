# Drawing and audit reference

## 2D drafting handoff

The project record is a UTF-8 JSON object, or the project field of a complete task. The scripts require no prompts, model configuration, 3D input or network access. Extract the source data according to the selected rule card. Keep sketch, review and formal delivery records distinct. Never fabricate materials or revisions to pass the preflight check.

| Field | Description |
|---|---|
| profile | One of the 14 codes. Use CUSTOM for other projects and UNSET when unknown |
| purpose / template | Purpose and template source. The template field only records the basis. The scripts do not load template files |
| unit / output_unit | Source coordinate unit and output unit, mm, cm, m, in or ft. If the latter is omitted, the source unit is used |
| scale | Paper scale string, such as "1:1" or "1:50". Model geometry uses true lengths |
| standards | Array of verified designation and edition strings. The tool flags items listed on this card but absent from the project. Do not add them blindly |
| basis / unresolved | Basis recorded for CUSTOM, and open items as a text array. Without a basis, use UNSET and keep the review |
| view_scope | single for a standalone view, multi for orthographic multiview. projection is first or third. left_view is the left view position, right or left |
| sheet / binding / margins_mm / weights_mm | Sheet size, left or none, left, bottom, right and top margins, and paper line weight group for the China mechanical card |
| decimal_mark / decimals | Decimal point or decimal comma, and displayed decimal places from 0 to 8. Numeric JSON values always use the decimal point |
| measured / dimension_text | True geometric value in the same unit, and the single plain-number text to verify. Displayed decimal places and rounding are judged separately |
| elevation_unit / elevation_value / elevation_mm | Written unit, written value and actual millimeter value of an architectural elevation. grid separates axis labels with ASCII commas |

Run `python scripts/project.py CN-M` to view the standards index and fields. When reading JSON, exit code 0 means input preflight completed, 1 means a blocking error, and 2 means items still await verification. Undefined project metadata does not automatically control drawing. Express it explicitly in entities, styles and checks.

## Projected diameters and decimals

For a linear dimension that measures a verified cylindrical diameter in an axial section, use the boolean field `diameter_symbol` set to true. This preserves the measurement placeholder and checks the diameter symbol on readback. A number such as .75 is accepted only when the active DIMZIN style suppresses the leading zero. Verify the unit independently.

## Drawing tasks

The root object uses project, entities, and optional layers and checks. Each object in entities has a unique id (1–64 alphanumeric characters, periods, hyphens or underscores), a type, an optional layer and the fields below. All points are [x,y]. Lengths and text heights use the source unit. Angles are degrees counterclockwise from the positive X direction.

| type | Additional fields |
|---|---|
| line | Two points p and q |
| polyline | Point list points, optional closed Boolean. Closed contours must not self-intersect |
| circle / arc | center, radius. Arcs also take two angles start and end |
| ellipse | center, major semi-major axis vector and ratio of minor to major axis |
| spline | points, fit points of a cubic spline, at least three |
| hatch | Simple polygon points, line spacing pitch and optional angle. Generic mode fills a single boundary with parallel lines. CN-M can add islands |
| text | p, value, optional height and angle. Single-line literal |
| linear | p, q, base baseline location point, optional angle, 0 for horizontal and 90 for vertical |
| diameter | center, radius, optional angle. Diameter dimensions are independent of circles and must be created as separate entities |

For CN-M extended layers and associations, see [Mechanical input](cn-input.en.md). Generic mode default layers are outline, fine, center, hidden, dim, text and hatch. Use the layers object to add or override working layers, for example `{"wall":[7,0.7,"Continuous"]}`, in the order ACI color number, paper line weight in millimeters, and linetype Continuous/CENTER/HIDDEN. Layer names use letters, digits, periods, hyphens or underscores. Default linetypes and colors are for review display and do not imply contract requirements. All geometry uses one fixed output unit, and built-in dimensions are output in decimal format. Composite feet-and-inches display requires an external adapter.

checks must come from the original requirements. Never use program results as expected values. count uses type and expected. Length checks use ids, mm and tolerance_mm. diameter checks circle diameter, measure checks the measured value of a native dimension, length checks line length, distance checks the distance between two circle centers, and clearance checks the center distance minus the sum of the two radii.

```json
{
  "project":{"profile":"CUSTOM","purpose":"Hole layout sketch","basis":"Sample dimension table","unit":"in","output_unit":"mm","scale":"1:1"},
  "entities":[
    {"id":"A","type":"circle","center":[0,0],"radius":0.125},
    {"id":"B","type":"circle","center":[2,0],"radius":0.125},
    {"id":"AB","type":"linear","p":[0,0],"q":[2,0],"base":[0,-0.6]}
  ],
  "checks":[
    {"op":"distance","ids":["A","B"],"mm":50.8,"tolerance_mm":0.0001},
    {"op":"count","type":"circle","expected":2}
  ]
}
```

## China mechanical complex views and native dimensions · 1.4.1 Beta

Start with [profile selection](profiles-en/CN-M.md), [views](cn-views.en.md) and [features and assemblies](cn-features.en.md). Follow the project's approved basis. Values below are software check parameters. Do not cite them as manufacturing tolerances prescribed by standards.

## Workflow selection

- When starting from scratch, distinguish functional requirements from test data. Definite 2D dimensions follow the regular task. If a true section is needed, first create an authorized copy of the part, fix the configuration and coordinate axes, export STEP, and verify units, solid count and at least one known dimension.
- With a model, export parts, configurations, versions, hidden, suppressed and excluded states, instance positions and the BOM from the native tree. External STEP is handled as solids only. A single solid allows a derived section. Multiple solids produce reference projections. Keep native files and change records.
- With a drawing, keep manual dimensions and the original. Input the view boundaries, origin, scale and section path of a DXF copy. When comparing candidate 3D parts, use only verified constraints for reverse modeling. Depths, hole bottoms, fits and back-side structures that a single projection cannot determine must be listed as open items.

## Section paths and evidence

1. Filter primary-direction cylindrical faces by axial completeness, hole radius and depth, and merge coaxial holes. Without a specified line, try an offset section along two rows of staggered holes, or try an aligned section from a center hinge point and two non-collinear rays. Rank candidates by geometric coverage and try at most six. Fallback records keep the reason. Insufficient hole axes, no verified solution or tied schemes require a notice. A given path that fails is returned unchanged.
2. Offset sections intersect with mutually parallel effective segments. Transition connecting segments do not count toward the developed width. Aligned sections keep the true length of each arm along its line. Verify the front and back of the cutting plane and the projection direction. Do not substitute the chord length between two endpoints for the developed length. After merging adjacent sections, remove artificial end walls and keep holes, islands and real steps.
3. Within the same OCCT geometry kernel, separately perform finite-face Boolean intersection, section curve solving and area recomputation. For each segment, check curves while staying 0.002 mm away from artificial trim edges. If the discrete two-way Hausdorff distance exceeds 0.01 mm, stop that candidate. Each segment's area allows max(0.01 mm², 0.04%), and the union allows max(0.02 mm², 0.05%). Back contours are completed with a hidden-line-removed projection that keeps the half-space. Visible curves are output as polylines and cannot be used to infer machining accuracy. Threads, standard parts not sectioned, longitudinally sectioned ribs, tangent degeneracies, rear structures after rotation and cross-assembly simplified representations require separate verification.
4. For existing native sections, project model section lines back onto the sheet using the transform, and report the length ratio located near the original drawing lines and the uncovered segments. One-way coverage does not answer extra lines, hidden relationships or design intent. Overlapping dimensions and construction lines may also match. Do not automatically classify low-coverage areas as drafting errors.

## Tolerance frames and BOMs

- Enter only the toleranced feature, attachment point, characteristic, value, diameter, material condition, datum features and ordered datums given by the design source. Leave gaps when no basis exists. Never guess functional tolerances from hole size, visual convention or templates. Check against the project edition of GB/T 1182, and additionally verify theoretically exact dimensions and the datum system.
- The software can write single-line native frames with at most three single-letter datums. Confirm cell order at the same attachment point, leader endpoints and actual text. Composite frames, common datums, datum material modifiers, projected tolerance zones and special symbols are not automatically simplified. Letter boxes, triangles and leaders use editable entities, and no native 3D constraints are created. A 2D point lying on a line does not prove correct design semantics.
- For the BOM, first separate top-level, parts-only and original-table hierarchy. Verify native references by instance path and configuration. Handle suppression and exclusion according to project settings. Hidden does not mean excluded. Per-set quantity of a subassembly and the global instance count must be kept separate, and parent rows and child rows must not be summed directly. Duplicate part numbers in a BOM may come from different branches. Item numbers must be unique. Keep blank part numbers and report them as missing, without merging them into adjacent rows. Do not add leaders arbitrarily for item numbers whose instances cannot be located.
- Compare against the actual template per GB/T 4458.2 and GB/T 10609.2. Keep full row tuples, order, hierarchy and headers. Each page auto-allocates at most 19 data rows. Long fields switch to text one size smaller. Return when overwidth or when the native table actually expands. Tables are review layouts. Formal organization title blocks, sign-off and BOM blocks require separate verification.

## Automatic collision avoidance and exit

Build placeholders in paper millimeter coordinates for contours, title block, border, tables, leaders, text and tolerance frames. Search candidates, try reordering, and rearrange the two overall dimensions in same-direction orthographic views. When needed, split into a section location sheet and a tolerance annotation sheet. Changing placement does not change tolerance values, original targets or source quantities. When no solution exists, keep the blocking reason and do not remove annotations. Only overall length and width and explicitly given control frames, datums and item numbers are generated automatically. Completeness of the dimensioning scheme, glyphs, detail spacing and final print legibility still require verification.

Reopen the new file to verify native CAD records, measured dimensions, full table rows, attachment points, layers, geometry, section hatching and text bounding boxes. HOLD requires resolving differences first. REVIEW means pending review. When the design basis is unclear or conflicts with approved documents, list the evidence from both sides. Raise only ambiguities that affect design decisions with the user.

## Independent witness for the flanged bush

Use `python scripts/section_check.py readback.dxf --centre 306 155 --bush 148 76 40 116 6 12 18 52` for the CN-M sample. Supply the centre of the sectional view bounding box, followed by flange OD, hub OD, bore diameter, pitch diameter, number of mounting holes, hole diameter, flange thickness and overall length. Locations and lengths use model millimetres. The script compares LINE and LWPOLYLINE geometry on the outline layer with the visible projection of the independently reconstructed far half. Use only for the horizontal single-hub fixture with a right-hand boss, even equally spaced through holes and the cut passing through the top and bottom hole axes. Other geometries require a separate model or approved reference.

## Drawing commands

Use from the drawing skill root directory. The advanced path was tested with Python 3.12 (advanced dependencies require 3.11–3.14), ezdxf 1.4.5, numpy, Shapely 2.2, cadquery-ocp-novtk 8.0.1.1.0, Windows AutoCAD 2024 Core Console and the .NET Framework compiler. Basic tasks only continue to use scripts/cad.py. No network or model API is required. First verify the local dependency environment. The offline package does not include CAD, fonts or Python dependencies.

~~~powershell
& ./native/build.ps1
python -B assets/demo14.py demo-input
python -B scripts/studio.py demo-input/plate.step --kind offset --spec demo-input/spec.json --out demo-review
~~~

Use a new name for each input directory and output directory. Running the sample creates a self-made three-hole plate. Values in the drawing are for software testing only. Remove route from spec to start path selection. Passing only the model with --kind offset or aligned automatically creates a review sheet without tolerances. --kind assembly is for reference projections of assembly STEP files. --kind crop is for specified views of original millimeter DXF files. --base-only writes only the base DXF and plan. Native frames and tables are not yet written, so the result cannot serve as a finished drawing. The environment variable AUTOCAD_CORE can point to the main executable of the same version. --dll accepts only CadReview14.dll compiled locally from the included source. The program uses a separate profile and a temporary working copy. Loading is limited to the temporary directory containing this compiled copy, and SECURELOAD is not lowered.

## Changes to the native workflow in this build

Temporary folders, models and output paths may contain Chinese characters and spaces. Keep TEMP on a local drive with no semicolon. The reader checks each generated dimension's handle against the stable CAD2D identifier, raw measured value, geometry block, decimal precision, style and visible number. Unsupported stacked or ambiguous text triggers review. Direct overrides on a generated linear dimension are blocked. This check does not parse arbitrary third-party annotations.

A configuration receives its own CONFIG column even when only the last page uses it. All rows in a hierarchical list require an integer level. Start at level 1 and never skip a parent. Preserve identity and order, use unique item strings and do not drop leading zeros. Each page after the first may continue the previous parent. Plan and source cells are both checked at reopen. A missing code remains under review. Automatic balloon placement requires explicit anchor evidence.

## spec.json

- name, number and revision correspond to drawing title, drawing number and revision. For long titles use a confirmed short name. note and legend are single-line remarks. The built-in review frame uses A3 landscape with millimeter output. For Chinese text and special symbols, verify local fonts first. Template samples use Latin script.
- route is optional. Specify kind, axes and path. axes are right-handed orthonormal unit vectors for the projection horizontal axis, vertical axis and normal, in that order. path uses projection-local millimeter points. Offset sections alternate same-direction finite straight lines with orthogonal connections. Aligned sections use three points forming two arms. When specified, the path is not changed automatically.
- datums maps letters to projection-local millimeter points. gdt is an array. Each item contains target, point_mm, basis, kind and value_mm, with optional diameter Boolean, modifier M or L, and ordered datums array. For specific kind support, see CODES in scripts/layout14.py. Datum and toleranced points lie on visible edges of the main view. Native attributes must have a source. Never use test points as production choices.
- BOM option one is bom_basis and a bom array. Each row has item string, part string, qty positive integer, and optional configuration. Original-table hierarchy additionally gives level positive integer and description string, kept verbatim on each page. Option two is sw_bom relative path and scope set to parts or top. The connector JSON must have the corresponding array and an empty unresolved list. Before generation, confirm that quantities have been computed per configuration, tree and exclusion policy. balloons is a dictionary mapping item numbers to projection points. When absent, keep the gap.
- crop requires view_name and a crop object. rect_mm is [left,bottom,right,top] on the DXF sheet, origin_mm is the sheet coordinate of the model origin, and view_scale is sheet length divided by model length. weights is an optional array of DXF lineweight codes. Only lines, circles, arcs, lightweight polylines, splines and ellipses fully inside the rectangle are taken. Original annotations, hatches and blocks are not copied with the view. --model assembly.step can be added, with crop giving the raw axes transform array of the SolidWorks view in the same configuration and the parent drawing line_m array of metric line segments, each segment ordered as two sets of 3D coordinates. This applies only to offset sections where the parent drawing and model are XY-aligned.
- For the advanced path, return code 2 means REVIEW or BASE_ONLY, and 1 means a blocking or runtime error. Check review.json or hold.json in the root directory. Read expected.json and review.json under page-01, and sheet.dwg, sheet.pdf, readback.dxf and measured.json under native. You must inspect the actual sheet. input.dxf is only the intermediate draft before native objects are written.

## Local execution

Use Python 3.10 or later in the skill directory. Actual verification used 3.12. Project preflight and the standards index need only the standard library. SVG preview also needs Pillow. DXF requires ezdxf, verified version 1.4.5. When the user requests installation, use `python -m pip install ezdxf==1.4.5 "Pillow>=11,<14"` in a separate virtual environment. If suitable dependencies already exist, run directly. On offline machines, prepare dependency packages for the matching OS and Python version from a trusted source in advance. The scripts do not install from the network.

```text
python scripts/project.py assets/part.json
python scripts/cad.py assets/part.json --out run-01
python scripts/preview.py run-01/drawing.dxf run-01/preview.svg
python scripts/cad.py assets/part.json --verify run-01/drawing.dxf
```

Apply the same pattern to other relative directories. --out accepts only a new directory. --dwg requires AutoCAD with Core Console, specified via --acad or AUTOCAD_CORE. Run only on trusted project copies. Prefer short English paths for the working path and the local temporary directory. The converter uses a separate /isolate profile, does not attach to the current window, and does not run scripts supplied by the input. When AutoCAD is not installed, deliver the DXF and state that the DWG was not generated.

```text
python scripts/cad.py assets/plan.json --out run-02 --dwg
python scripts/cad.py assets/plan.json --verify run-02/drawing.dwg
python scripts/preview.py run-02/readback.dxf run-02/preview.svg
```

Output includes the task copy, DXF, optional DWG and readback DXF, and audit.json. 0 means implemented checks passed, 1 means input or runtime failure, 2 means project items await verification, and 3 means file differences. --verify alone compares same-source entities written by the program with the CAD2D identifier, reports only file-level checks, and does not audit unfamiliar DWG files or design correctness. An interrupted run may leave partial files. If the check report was not generated, do not report success based on them.

Readback covers primary entity IDs, unit conversion, layer properties, supported geometry fields, dimension overrides, main display parameters and specified values. Splines are rechecked for fit points and degree, without checking all knot weights or geometric equivalence between arbitrary curves. Model space uses 2D coordinates and a single primary scale. CN-M additionally supports polygon inner holes, a simplified review frame, and text height and linetype checks. See [usage rules](cn-input.en.md). Approved templates, plot fonts, formal title blocks, assembly BOMs, viewports, text collisions and production tolerances are handled separately. SVG is for visual checking and fits the page to the extents. It does not prove true paper scale or the availability of native plot fonts.
