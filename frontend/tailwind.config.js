/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      colors: {
        canvas: "#0B111B",
        surface: "#121A27",
        inset: "#182233",
        hover: "#1E2B40",
        "border-default": "#243247",
        "border-strong": "#334764",
        "border-control": "#5B7192",
        accent: {
          sky: "#60B6DF",
          primary: "#0E7490",
          "primary-hover": "#155E75",
          indigo: "#A5B4FC",
          "indigo-fill": "#4338CA",
        },
        risk: {
          high: "#F28B9C",
          "high-fill": "#BE123C",
          medium: "#F3C669",
          low: "#4ADE9E",
          "low-fill": "#047857",
        },
      },
      boxShadow: {
        card: "0 1px 2px rgba(0, 0, 0, 0.3)",
        modal: "0 12px 28px -6px rgba(0, 0, 0, 0.55)",
      },
    },
  },
  plugins: [],
};
