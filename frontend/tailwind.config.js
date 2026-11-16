/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "rgb(var(--wegagen-orange) / <alpha-value>)",
          accent: "rgb(var(--wegagen-orange) / <alpha-value>)",
        },
        ink: {
          DEFAULT: "rgb(var(--wegagen-slate) / <alpha-value>)",
          strong: "rgb(var(--wegagen-deep-blue) / <alpha-value>)",
          muted: "rgb(var(--wegagen-slate) / <alpha-value>)",
        },
        surface: {
          DEFAULT: "rgb(var(--wegagen-white) / <alpha-value>)",
          alt: "rgb(var(--wegagen-slate) / 0.04)",
        },
        line: "rgb(var(--wegagen-slate) / 0.2)",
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
