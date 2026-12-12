/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./components/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        // GU ThesisTrack design tokens (enterprise redesign, Dec 2026)
        navy: { 950: "#0F1E3A", 900: "#192F59", 800: "#213A68", 700: "#2A4A82", 600: "#35599B" },
        emerald: { 50: "#EAF7EE", 100: "#D3F0DC", 200: "#A8E0BB", 300: "#74CC93", 400: "#3DB166", 500: "#3DB166", 600: "#2B9A58", 700: "#1E7A46", 800: "#17603A", 900: "#124A2D" },
        gold: { DEFAULT: "#EF7F22", light: "#F59A4D", dark: "#B95A0E" },
        paper: "#F3F6F8",
        ink: "#172638",
        muted: "#687789",
        line: "#E3E9EF",
        success: "#1E7A46",
        warning: "#EA9A37",
        danger: "#C94D4D",
        info: "#3975B8",
      },
      fontFamily: {
        sans: ["var(--font-inter)", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "Roboto", "Helvetica Neue", "Arial", "sans-serif"],
        serif: ["Georgia", "Times New Roman", "serif"],
      },
    },
  },
  plugins: [],
};
