/** @type {import('tailwindcss').Config} */

// ─────────────────────────────────────────────────────────────────────────────
// StoryGrid brand tokens. Everything visual comes from this block and from
// src/index.css. To match the company's identity, change the values here (and
// the logo in src/components/Logo.tsx). See BRAND.md.
// ─────────────────────────────────────────────────────────────────────────────
const BRAND = {
  // One flat signal colour. Used for the logo mark, highlights, links, and the due-badge.
  accent: { 50: "#FFF1E6", 100: "#FFDFC7", 500: "#FF6A00", 600: "#F25C05", 700: "#C44900" },
  // Neutral ink scale. 900 is the main text and button colour.
  ink: { 950: "#2E1000", 900: "#401800", 800: "#572200", 700: "#6E2C00", 500: "#9C5424", 300: "#E0A87E", 200: "#F7CFAE", 100: "#FCE4D0", 50: "#FFF3E9" },
  // Errors and CMYK warnings.
  alert: { 100: "#FFE3D6", 600: "#D9380B", 700: "#B02A05" },
  fonts: {
    text: ['"Fira Sans"', "sans-serif"],
    mono: ['"IBM Plex Mono"', "ui-monospace", "Consolas", "monospace"],
  },
};

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    // Square corners everywhere: the grid is the identity.
    borderRadius: { none: "0", sm: "3px", DEFAULT: "4px", md: "4px", lg: "4px", xl: "4px", "2xl": "4px", full: "999px" },
    // Hard offset shadows instead of soft blurs.
    boxShadow: { none: "none", sm: "none", DEFAULT: "none", md: "none", lg: "none", xl: "none" },
    extend: {
      colors: { black: "#2B1000", ink: BRAND.ink, accent: BRAND.accent, alert: BRAND.alert },
      fontFamily: { sans: BRAND.fonts.text, mono: BRAND.fonts.mono },
    },
  },
  plugins: [],
};
