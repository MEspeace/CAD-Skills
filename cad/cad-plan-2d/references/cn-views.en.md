# Mechanical Views and Sections

[简体中文](cn-views.md) · [CN-M](profiles-en/CN-M.md) · [All profiles](index.md)

## Selecting Views

Based on Chapters 4 and 5 of GB/T 4458.1-2002, GB/T 14692-2008, and GB/T 17451-1998. The front view should express the key shape and the working or machining position. First determine the projection direction and zero point, then remove ambiguity using other directions. Symmetric does not mean identical, and offsets, counterbores, left and right hand, and reverse-side machining all require evidence.

| Basic view | Side of the front view in first angle | Side of the front view in third angle |
|---|---|---|
| Left view | Right | Left |
| Right view | Left | Right |
| Top view | Below | Above |
| Bottom view | Above | Below |

First read the contract and the projection symbol. Chinese mechanical review sketches may suggest first angle with the assumption noted, and an approved title block takes precedence. In first angle, the front and top views share width, the front and side views share height, and the top and side views share depth. Repositioning in third angle does not change these projection constraints. When switching projection, reposition entire views and check text, hidden lines, and section arrows. Do not change only the title block or mirror an asymmetric part. Directional views, rotated auxiliary views, and separately indexed detail views are handled first according to their direction markings and do not follow the table above.

## Determining Sections

Based on GB/T 4458.6-2002 and GB/T 17452-1998. First mark the parent view and cutting path, and check arrows, letters, indexes, and scale, then establish the cut plane and viewing direction. Distinguish sectional views from cross-sections. Sectional views also require handling of the projection visible beyond the cutting plane. Keep candidates when the cutting plane, arrangement, or scale is not unique. The following steps are design and review methods, and the 2D scripts only verify explicit declarations and the provided entities.

| Case | Operations and common errors |
|---|---|
| Full section | Obtain the material boundary from the cutting plane and add visible outlines. Blind hole ends, internal steps, and cavity bottoms must not be drawn through. Omitting section labels must be justifiable |
| Half section | Confirm symmetry or near symmetry, with asymmetric portions expressed separately. Divide the internal and external representation at the centerline, and when the axis coincides with a solid edge, check whether a local section is needed |
| Local section | Use a wavy line or double zigzag line to indicate the local boundary, avoiding overlap with outlines. Specific revolved bodies may use the axis as the boundary under the permitted conditions |
| Stepped section | Take section lines segment by segment along the parallel cutting planes. Connecting segments of the path indicate cutting plane changes and are neither counted in true width nor generated as solid transition edges. Check whether structures at the steps are cut into fragments, and special treatments such as common axes must be considered together with the drawing |
| Aligned section | Intersecting cutting planes are rotated about their line of intersection onto the same projection plane, and the true length and adjacent outlines are checked separately. Do not shorten inclined segments directly by their paper projection. When an unfolded representation is used, mark it explicitly and check its applicability |
| Removed and revolved cross-sections | Removed cross-section boundaries use continuous thick lines. Revolved cross-sections use continuous thin lines and keep the original view outlines. Check the cutting position, direction, and cross-section identity separately |
| Break representation | Compare the uncompressed design length with the dimension spanning the break. The sum of visible segments cannot replace the full length. Mark for review when omitted segments contain structural changes or full-length evidence is missing. Do not eliminate differences by free scaling |
| Detail view | Verify the parent view, circled region, detail label, and independent magnification. Crop first and then convert, comparing only the same visible extent. The parent view may itself be a sectional view. The detail scale does not change actual dimensions |

## Section Hatching

Handle according to Chapter 4 of GB/T 4457.5-2013 and GB/T 17453-2005. Separate the outer contour and inner holes according to their nesting relationships. The outer boundary is closed, inner holes lie within the material contour, and the voids of holes, slots, and cavities remain unhatched. When the outer and inner edges touch, use the true open boundary instead. Hatch lines are mainly continuous thin lines, generally at 45° to the main outline or line of symmetry, and another angle is chosen when they could be confused with outlines. Spacing is determined by readability, and the 3 mm in the example is not to be treated as a national standard limit.

Identical section representations of the same part keep consistent direction and spacing, and adjacent metal parts are distinguished by direction or spacing. For thin parts, composite parts, longitudinally cut ribs, fasteners, shafts, and rolling elements, first verify whether they should be shown unsectioned or according to special rules. Special symbols for large areas, omissions, very thin materials, or nonmetallic materials must not be replaced wholesale by ordinary parallel-line hatching. Adjacent parts, material identity, and clipping regions must be given explicitly or confirmed with evidence.

## Before Delivery

Against the section index and parent view, check two-way projection, dimension definition points, long-dash intersections of centerlines, detail scales, and hatch residue. Whenever the cutting plane or fit intent is unconfirmed, or geometric evidence is missing, conclusions are limited to the checked portions. Handwritten text, technical requirements, and signatures on existing drawings remain unchanged.
