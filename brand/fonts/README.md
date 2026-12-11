# Typography assets

The renderer accepts a font path per language. For production, provide and retain the license for:
- Tanglish: a font with Tamil and Latin glyph coverage (for example, Noto Sans Tamil).
- Hindi: a font with Devanagari and Latin glyph coverage (for example, Noto Sans Devanagari).
- English: a premium, legible Latin font (for example, Inter).

Place the font files in this directory and set the corresponding paths in the deployment environment. Do not assume a system font has complete Tamil or Devanagari glyph coverage. The CI tests use English fallback rendering only; multilingual font rendering still requires the licensed font files.
