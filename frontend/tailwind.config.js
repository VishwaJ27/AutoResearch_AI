/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        // Base surfaces
        surface: {
          DEFAULT: "#0d1117",   // page background
          1: "#161b22",         // cards / sidebar
          2: "#1c2128",         // elevated cards
          3: "#21262d",         // hover states
          4: "#2d333b",         // borders / separators
        },
        // Accent — electric blue
        accent: {
          DEFAULT: "#2f81f7",
          hover:   "#388bfd",
          muted:   "#1f4e8c",
          subtle:  "#121d2f",
        },
        // Gold accent for highlights
        gold: {
          DEFAULT: "#d4a843",
          muted:   "#7a5c1e",
          subtle:  "#1e160a",
        },
        // Text hierarchy
        text: {
          primary:   "#e6edf3",
          secondary: "#8b949e",
          muted:     "#484f58",
          link:      "#2f81f7",
        },
        // Status
        success: { DEFAULT: "#3fb950", subtle: "#0d2517" },
        warning: { DEFAULT: "#d29922", subtle: "#201c00" },
        danger:  { DEFAULT: "#f85149", subtle: "#2d1111" },
        info:    { DEFAULT: "#58a6ff", subtle: "#0c1d35" },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "Fira Code", "monospace"],
      },
      boxShadow: {
        card:  "0 1px 3px rgba(0,0,0,.4), 0 0 0 1px rgba(48,54,61,.6)",
        glow:  "0 0 20px rgba(47,129,247,.25)",
        "glow-gold": "0 0 20px rgba(212,168,67,.2)",
      },
      animation: {
        "fade-in":    "fadeIn .2s ease-out",
        "slide-in":   "slideIn .25s ease-out",
        "pulse-slow": "pulse 3s cubic-bezier(.4,0,.6,1) infinite",
        "spin-slow":  "spin 2s linear infinite",
      },
      keyframes: {
        fadeIn:  { from: { opacity: 0 }, to: { opacity: 1 } },
        slideIn: { from: { opacity: 0, transform: "translateY(8px)" }, to: { opacity: 1, transform: "translateY(0)" } },
      },
    },
  },
  plugins: [],
};
