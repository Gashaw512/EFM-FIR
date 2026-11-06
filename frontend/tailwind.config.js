/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: { DEFAULT: "#112E82", accent: "#FFB612" },
        ink: { DEFAULT: "#1E293B", strong: "#0F172A", muted: "#64748B" },
        surface: { DEFAULT: "#F8FAFC", alt: "#F1F5F9" },
        line: "#E2E8F0",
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
