/** @type {import('tailwindcss').Config} */

// ─────────────────────────────────────────────────────────────────────────────
// StoryGrid brand tokens. Everything visual comes from this block and from
// src/index.css. To match the company's identity, change the values here (and
// the logo in src/components/Logo.tsx). See BRAND.md.
// ─────────────────────────────────────────────────────────────────────────────
const BRAND = {
  // One flat signal colour. Used for the logo mark, highlights, links, and the due-badge.
  accent: { 50: "#FFF1ED", 100: "#FFE1D8", 500: "#FF4A1C", 600: "#E63A0D", 700: "#B82D07" },
  // Neutral ink scale. 900 is the main text and button colour.
  ink: { 950: "#0A0A0A", 900: "#111111", 800: "#262626", 700: "#3D3D3D", 500: "#6B6B6B", 300: "#B3B3B3", 200: "#D9D9D9", 100: "#EBEBEB", 50: "#F5F5F4" },
  // Errors and CMYK warnings.
  alert: { 100: "#FBE3EA", 600: "#C4124B", 700: "#A3103F" },
  fonts: {
    text: ['"Archivo Variable"', "Archivo", '"Helvetica Neue"', "Arial", "sans-serif"],
    mono: ['"IBM Plex Mono"', "ui-monospace", "Consolas", "monospace"],
  },
};

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    // Square corners everywhere: the grid is the identity.
    borderRadius: { none: "0px", sm: "0px", DEFAULT: "0px", md: "0px", lg: "0px", xl: "0px", "2xl": "0px", full: "0px" },
    // Hard offset shadows instead of soft blurs.
    boxShadow: { none: "none", sm: "none", DEFAULT: "2px 2px 0 0 #0A0A0A", md: "3px 3px 0 0 #0A0A0A", lg: "6px 6px 0 0 #0A0A0A", xl: "8px 8px 0 0 #0A0A0A" },
    extend: {
      colors: { ink: BRAND.ink, accent: BRAND.accent, alert: BRAND.alert },
      fontFamily: { sans: BRAND.fonts.text, mono: BRAND.fonts.mono },
    },
  },
  plugins: [],
};
