/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "rgb(var(--efm-orange) / <alpha-value>)",
          accent: "rgb(var(--efm-orange) / <alpha-value>)",
        },
        ink: {
          DEFAULT: "rgb(var(--efm-slate) / <alpha-value>)",
          strong: "rgb(var(--efm-navy) / <alpha-value>)",
          muted: "rgb(var(--efm-slate) / <alpha-value>)",
        },
        surface: {
          DEFAULT: "rgb(var(--efm-white) / <alpha-value>)",
          alt: "rgb(var(--efm-slate) / 0.04)",
        },
        line: "rgb(var(--efm-slate) / 0.2)",
        success: "#15803D",
        warning: "#D97706",
        danger: "#DC2626",
        info: "#2563EB",
      },
      fontFamily: { sans: ["Inter", "Segoe UI", "system-ui", "sans-serif"] },
    },
  },
  plugins: [],
};
