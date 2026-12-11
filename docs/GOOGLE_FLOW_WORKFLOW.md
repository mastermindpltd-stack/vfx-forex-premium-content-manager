# Google Flow visual workflow

Google Flow is the visual-generation step. It is not called by GitHub Actions; export the image from Flow and add it to the repository before dispatching the packaging workflow.

## Character reference
Use `brand/dr_wolf_reference.jpg` as the approved DR.WOLF identity reference. Preserve the same face, hairstyle, beard, skin tone and recognizable identity. Black luxury hoodie with subtle gold VFX FOREX chest branding. Premium dark trading studio, restrained gold accents, realistic cinematic lighting.

## Prompt for a daily background
Create one photorealistic vertical 9:16 editorial background for VFX FOREX featuring the exact same DR.WOLF person from the supplied reference image. Preserve facial identity, facial proportions, hairstyle and beard. He wears a premium black hoodie with small tasteful gold VFX FOREX chest branding. Place him in a sophisticated dark trading studio with softly blurred market monitors in the background. Composition: character in the upper-middle area; leave clean dark negative space in the lower 40 percent for separately typeset educational copy. Premium editorial photography, realistic skin texture, clean hands, natural expression, restrained black/charcoal/gold palette. No words, no letters, no numbers, no logos other than subtle hoodie branding, no watermarks, no fake price chart labels, no UI overlays, no extra people. Topic: stop-loss distance and position sizing.

## Export/import
1. Generate and review the visual in Google Flow. Keep the same DR.WOLF reference attached.
2. Export a clean PNG or high-quality JPG without added text.
3. Add it to the repository at `input/google-flow/dr_wolf_daily.png` (create the folder if needed).
4. Review `data/daily_brief.json` and `data/daily_draft.json`; update the topic, verified facts, source references and copy. Never leave unverified current-market claims in the draft.
5. In GitHub Actions, run **Manual VFX FOREX Daily Content**. Confirm the approved reference input and supply the brief, draft and Flow image paths.
6. The workflow validates the files, composes 1080×1350 feed and 1080×1920 story assets, packages a dated ZIP and updates dashboard history. It does not publish to Instagram.

## Important
- Do not add the generated Flow image if it contains text, watermarks, malformed hands or an inconsistent face.
- Review the final feed/story preview before posting.
- The first manual workflow run should be treated as a sample QA run.
