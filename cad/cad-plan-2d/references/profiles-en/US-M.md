# US-M · United States ASME · Mechanical

Use the [1.5.7 section policy](../offset157.md) and [feature and surface checks](../size157.md) for offset sections.

For single parts, apply [independent section acceptance](../review156.md). Use the specified direction and units. Check the original solid against the section, rear edges, centre lines and native dimensions.

[简体中文](../profiles/US-M.md) · [All profiles](../index.md)

## Basis and scope
Use these references to identify candidate editions. Confirm the contract, country of adoption and current status. Catalog records cannot establish compliance with individual clauses.
- [ASME Y14.2-2014 (R2020)](https://www.asme.org/codes-standards/find-codes-standards/y14-2-line-conventions-lettering)
- [ASME Y14.3-2012 (R2024)](https://www.asme.org/codes-standards/find-codes-standards/y14-3-orthographic-pictorial-views?productKey=N00312)
- [ASME Y14.5-2018 (R2024)](https://www.asme.org/codes-standards/find-codes-standards/y14-5-dimensioning-tolerancing)

## Drawing checks
Verify units, scale and the drawing template. For multiple orthographic views, check the projection method and view positions. In first-angle projection the left view is placed on the right. In third-angle projection it is on the left. Check the projection symbol independently of the country. Check the outer envelope, centre distances, hole count, sections, datums, dimension chains and measured values.

Check line conventions and lettering against Y14.2, orthographic and pictorial views against Y14.3, and dimensioning and tolerancing against Y14.5. First read the title block to confirm inches or millimetres, the projection convention and the decimal precision rules. Never infer an unspecified tolerance from the number of decimal places. Do not carry ISO GPS defaults into ASME drawings without an explicit basis.

Additional project fields include `gdt_basis`, `precision`. Use the fields to identify missing information. Confirm applicability against the project.

## Checking hole openings in a full sectional view

Check cut material boundaries and visible outlines of the retained part separately. When the cutting plane contains a through-hole axis, project both ends of the bore in the viewing direction. Use continuous thick lines for rim edges visible behind the cutting plane. Keep the opening unhatched. A centreline, extension line or hatch cannot replace a visible edge. Evaluate blind holes, counterbores, local sections and approved simplifications individually. Never close every gap by default.

Independently project the retained half with hidden lines removed using the source dimensions, or compare with an approved sectional view. Report both missing and extra lines. Checking only against the generated entity list cannot detect edges omitted by the generator itself.

## Release conditions
Verify against the project editions of the original standards, the contract and approved template. Public catalogs confirm identifiers and scope only. Never claim that clauses, conventions or numbers have been verified without the relevant text. List unresolved questions, editions, units and the actual extent of testing.
