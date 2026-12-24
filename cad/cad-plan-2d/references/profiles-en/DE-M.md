# DE-M · Germany DIN · Mechanical

Use the [1.5.7 section policy](../offset157.md) and [feature and surface checks](../size157.md) for offset sections.

For single parts, apply [independent section acceptance](../review156.md). Use the specified direction and units. Check the original solid against the section, rear edges, centre lines and native dimensions.

[简体中文](../profiles/DE-M.md) · [All profiles](../index.md)

## Basis and scope
Use these references to identify candidate editions. Confirm the contract, country of adoption and current status. Catalog records cannot establish compliance with individual clauses.
- [DIN EN ISO 128-2:2023-06](https://www.dinmedia.de/en/standard/din-en-iso-128-2/361281642)
- [DIN EN ISO 128-3:2024-06](https://www.dinmedia.de/de/norm/din-en-iso-128-3/359489181)
- [DIN EN ISO 129-1:2022-02](https://www.dinmedia.de/de/norm/din-en-iso-129-1/333197796)
- [DIN EN ISO 1101:2017-09](https://www.dinmedia.de/en/standard/din-en-iso-1101/258479779)

## Drawing checks
Verify units, scale and the drawing template. For multiple orthographic views, check the projection method and view positions. In first-angle projection the left view is placed on the right. In third-angle projection it is on the left. Check the projection symbol independently of the country. Check the outer envelope, centre distances, hole count, sections, datums, dimension chains and measured values.

File the documents by the German adoption date. DIN EN ISO 129-1:2022-02 corresponds to EN ISO 129-1:2019 with A1:2021. Specify the decimal separator, numeric precision and title-block language. Store numbers in dedicated fields to avoid interpreting a German decimal comma as a list separator. Read dimensions back after export.

Additional project fields include `gps_basis`, `decimal_mark`. Use the fields to identify missing information. Confirm applicability against the project.

## Supporting references and edition history
- [EN ISO 129-1:2019 + A1:2021](https://store.uni.com/en/en-iso-129-1-2019-a1-2021)
- [ISO 128-2:2022 §5.1 public preview](https://cdn.standards.iteh.ai/samples/83355/10bb39d36fc34caeb80ecd25347ddb0c/ISO-128-2-2022.pdf#page=12)

Only if the project confirms ISO 128-2:2022 §5.1, check extra-wide, wide and narrow lines in the ratio 4∶2∶1. One example uses 1.00, 0.50 and 0.25 mm. Do not impose the three-width ratio on the two-width system for Chinese mechanical drawings.

## Checking hole openings in a full sectional view

Check cut material boundaries and visible outlines of the retained part separately. When the cutting plane contains a through-hole axis, project both ends of the bore in the viewing direction. Use continuous thick lines for rim edges visible behind the cutting plane. Keep the opening unhatched. A centreline, extension line or hatch cannot replace a visible edge. Evaluate blind holes, counterbores, local sections and approved simplifications individually. Never close every gap by default.

Independently project the retained half with hidden lines removed using the source dimensions, or compare with an approved sectional view. Report both missing and extra lines. Checking only against the generated entity list cannot detect edges omitted by the generator itself.

## Release conditions
Verify against the project editions of the original standards, the contract and approved template. Public catalogs confirm identifiers and scope only. Never claim that clauses, conventions or numbers have been verified without the relevant text. List unresolved questions, editions, units and the actual extent of testing.
