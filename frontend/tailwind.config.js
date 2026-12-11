/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./components/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        // GU ThesisTrack design tokens (enterprise redesign, Dec 2026)
        navy: { 950: "#0B1929", 900: "#10243A", 800: "#16324F", 700: "#1E4266", 600: "#24507F" },
        emerald: { 50: "#EAF4EF", 100: "#D5E8DD", 200: "#A9D2BC", 300: "#7FBF9D", 600: "#23835F", 700: "#176B50", 800: "#125740", 900: "#0E4534" },
        gold: { DEFAULT: "#C49A45", light: "#D9B36A", dark: "#9A7A32" },
        paper: "#F3F6F8",
        ink: "#172638",
        muted: "#687789",
        line: "#E3E9EF",
        success: "#16835D",
        warning: "#D49A35",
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
