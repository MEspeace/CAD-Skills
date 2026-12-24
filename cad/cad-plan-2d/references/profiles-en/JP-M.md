# JP-M · Japan JIS · Mechanical

Use the [1.5.7 section policy](../offset157.md) and [feature and surface checks](../size157.md) for offset sections.

For single parts, apply [independent section acceptance](../review156.md). Use the specified direction and units. Check the original solid against the section, rear edges, centre lines and native dimensions.

[简体中文](../profiles/JP-M.md) · [All profiles](../index.md)

## Basis and scope
Use these references to identify candidate editions. Confirm the contract, country of adoption and current status. Catalog records cannot establish compliance with individual clauses.
- [JIS B 0001:2019](https://webdesk.jsa.or.jp/books/W11M0090/index/?bunsyo_id=JIS+B+0001%3A2019)
- [JIS Z 8315-2:1999](https://webdesk.jsa.or.jp/books/W11M0090/index/?bunsyo_id=JIS+Z+8315-2%3A1999)
- [JIS Z 8312:1999](https://webdesk.jsa.or.jp/books/W11M0090/index/?bunsyo_id=JIS+Z+8312%3A1999)

## Drawing checks
Verify units, scale and the drawing template. For multiple orthographic views, check the projection method and view positions. In first-angle projection the left view is placed on the right. In third-angle projection it is on the left. Check the projection symbol independently of the country. Check the outer envelope, centre distances, hole count, sections, datums, dimension chains and measured values.

Check part drawings (部品図) and assembly drawings (組立図) separately. Confirm the projection symbol and units. Reconcile part numbers (部品番号), note glyphs and quantities with the assembly parts list. Use only approved fits and surface requirements. Check that the Japanese font displays 穴, 仕上げ and the diameter symbol. Avoid substituting a Chinese bigfont.

Additional project fields include `japanese_font`, `fit_basis`. Use the fields to identify missing information. Confirm applicability against the project.

## Checking hole openings in a full sectional view

Check cut material boundaries and visible outlines of the retained part separately. When the cutting plane contains a through-hole axis, project both ends of the bore in the viewing direction. Use continuous thick lines for rim edges visible behind the cutting plane. Keep the opening unhatched. A centreline, extension line or hatch cannot replace a visible edge. Evaluate blind holes, counterbores, local sections and approved simplifications individually. Never close every gap by default.

Independently project the retained half with hidden lines removed using the source dimensions, or compare with an approved sectional view. Report both missing and extra lines. Checking only against the generated entity list cannot detect edges omitted by the generator itself.

## Release conditions
Verify against the project editions of the original standards, the contract and approved template. Public catalogs confirm identifiers and scope only. Never claim that clauses, conventions or numbers have been verified without the relevant text. List unresolved questions, editions, units and the actual extent of testing.
