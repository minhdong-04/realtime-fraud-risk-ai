/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "-apple-system", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        bg: "var(--bg)",
        surface: "var(--surface)",
        inset: "var(--surface-inset)",
        hover: "var(--surface-hover)",
        "border-default": "var(--border)",
        "border-strong": "var(--border-strong)",
        "text-primary": "var(--text)",
        "text-secondary": "var(--text-secondary)",
        "text-muted": "var(--text-muted)",
        accent: {
          DEFAULT: "var(--accent)",
          hover: "var(--accent-hover)",
          text: "var(--accent-text)",
          soft: "var(--accent-soft)",
          border: "var(--accent-border)",
        },
        risk: {
          high: "var(--risk-high)",
          "high-fill": "var(--risk-high-fill)",
          "high-soft": "var(--risk-high-soft)",
          "high-border": "var(--risk-high-border)",
          medium: "var(--risk-medium)",
          "medium-fill": "var(--risk-medium-fill)",
          "medium-soft": "var(--risk-medium-soft)",
          "medium-border": "var(--risk-medium-border)",
          low: "var(--risk-low)",
          "low-fill": "var(--risk-low-fill)",
          "low-soft": "var(--risk-low-soft)",
          "low-border": "var(--risk-low-border)",
        },
        shap: {
          pos: "var(--shap-pos)",
          "pos-text": "var(--shap-pos-text)",
          neg: "var(--shap-neg)",
          "neg-text": "var(--shap-neg-text)",
        },
      },
      boxShadow: {
        card: "var(--shadow-card)",
        modal: "var(--shadow-modal)",
      },
    },
  },
  plugins: [],
};
