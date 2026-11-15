# StoryGrid brand tokens

The look is driven by a few tokens, so matching the company's real identity is a small change.

| What | Where |
| --- | --- |
| Accent colour, ink greys, alert colour, font stacks | `BRAND` block at the top of `tailwind.config.js` |
| Corner radius (square) and shadows (hard offset) | `theme.borderRadius` and `theme.boxShadow` in `tailwind.config.js` |
| Button, input, label, panel styles and the display type | `src/index.css` |
| Logo mark and wordmark | `src/components/Logo.tsx` and `public/favicon.svg` |
| Fonts (self-hosted, no CDN) | `@fontsource-variable/archivo` and `@fontsource/ibm-plex-mono`, imported in `src/main.tsx` |

To use a company typeface, add its font files or an `@font-face` rule, then put its name first in `BRAND.fonts` and in the `.font-display` rule in `src/index.css`.

The mark and wordmark are placeholders. Replace `Logo.tsx` and `favicon.svg` with the real logo.
