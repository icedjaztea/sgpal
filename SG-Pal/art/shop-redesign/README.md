# Room-matched shop props

Art source: host_image (Codex image generation), 11 December 2026. Actual model and monetary cost were not exposed by the host tool. One generated 4-by-4 sheet, 14 occupied cells. Reference: sgpal/web/assets/room.png. Source receipt: source/job.json.

Brief: match the warm sunset Singapore BTO room, charcoal-brown stepped outlines, teak, jade foliage, cream ceramic, terracotta and muted lilac; slightly overhead three-quarter camera; no text, floor, or exterior shadows; transparent separated cells. Subjects in row order: plant, kopi cup with saucer, Peranakan tile on stand, orchid, cloud table lamp, books, stitched star cushion, paper lantern, rattan pet bed, kibble bowl, striped ball, cactus, basket fern, station clock. Last two cells empty.

Packaging: tools/build_shop_art.py extracts 14 silhouettes, reduces each to at most 52px with binary alpha and 48 colours, and creates seven accent colour editions for the original eight designs (70 total). Atlas cells are 64px with a consistent baseline. Existing catalogue IDs are unchanged. Runtime asset and manifest: sgpal/web/assets/shop/. Shared rendering: sgpal/web/shop-art.js.

QA: all source objects have transparent cell margins; all 70 catalogue art keys are represented; atlas inspected at native size; phone shop and placed room artwork visually inspected. Palette editions deliberately change accents while retaining the shaded base artwork. No character animation was generated.

## Pixel revision 2

The first pass was rejected as too finely textured. All fourteen shapes were redrawn using Codex host image generation with the old atlas and room as references. Source: pixel-v2/generated.png; receipt: pixel-v2/job.json. Brief: large square clusters, consistent stepped charcoal outlines, flat solid colours, two or three shades per material, no texture/dither/grain; simplify wicker to bands and food to chunky clusters. Same subject order and transparent atlas layout.

The build now finds empty source gutters (the generated row spacing was approximate), reduces each object to at most 26 logical pixels and 12 colours, applies binary alpha, and enlarges exactly 2x with nearest sampling. All 70 entries retain their original IDs and artwork mapping. Verified the whole atlas uses uniform 2-by-2 pixel blocks and binary alpha; checked home and shop at 390x844. Runtime cache version: room-props-2.
