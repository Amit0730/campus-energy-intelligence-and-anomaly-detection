/** @type {import('tailwindcss').Config} */
const config = {
  darkMode: "class",
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      /* ── Colors referencing CSS custom properties ── */
      colors: {
        /* Surfaces */
        "nx-bg":          "var(--color-bg)",
        "nx-surface":     "var(--color-surface)",
        "nx-surface-2":   "var(--color-surface-secondary)",
        "nx-surface-3":   "var(--color-surface-tertiary)",
        "nx-elevated":    "var(--color-surface-elevated)",
        "nx-sidebar":     "var(--color-sidebar)",

        /* Text */
        "nx-text":        "var(--color-text-primary)",
        "nx-text-2":      "var(--color-text-secondary)",
        "nx-text-muted":  "var(--color-text-muted)",
        "nx-text-inv":    "var(--color-text-inverse)",

        /* Borders */
        "nx-border":      "var(--color-border)",
        "nx-border-sub":  "var(--color-border-subtle)",

        /* Actions */
        "nx-action":      "var(--color-action)",
        "nx-action-hov":  "var(--color-action-hover)",
        "nx-action-fg":   "var(--color-action-fg)",
        "nx-sel-bg":      "var(--color-selected-bg)",
        "nx-sel-text":    "var(--color-selected-text)",

        /* Green brand scale */
        green: {
          50:  "var(--green-50)",
          100: "var(--green-100)",
          200: "var(--green-200)",
          300: "var(--green-300)",
          400: "var(--green-400)",
          500: "var(--green-500)",
          600: "var(--green-600)",
          700: "var(--green-700)",
          800: "var(--green-800)",
          900: "var(--green-900)",
          950: "var(--green-950)",
        },

        /* Semantic */
        "nx-success":     "var(--color-success)",
        "nx-info":        "var(--color-info)",
        "nx-warning":     "var(--color-warning)",
        "nx-critical":    "var(--color-critical)",
        "nx-offline":     "var(--color-offline)",
        "nx-maint":       "var(--color-maintenance)",

        /* Chart palette */
        "chart-actual":   "var(--chart-actual)",
        "chart-forecast": "var(--chart-forecast)",
        "chart-baseline": "var(--chart-baseline)",
        "chart-solar":    "var(--chart-solar)",
        "chart-grid":     "var(--chart-grid-elec)",
        "chart-battery":  "var(--chart-battery)",
        "chart-carbon":   "var(--chart-carbon)",
        "chart-anomaly":  "var(--chart-anomaly)",
      },

      /* ── Typography ───────────────────────────────── */
      fontFamily: {
        sans:    ["var(--font-inter)", "Inter", "system-ui", "sans-serif"],
        display: ["var(--font-space-grotesk)", "Space Grotesk", "Inter", "sans-serif"],
        mono:    ["var(--font-jetbrains-mono)", "JetBrains Mono", "Fira Code", "monospace"],
      },
      fontSize: {
        "2xs": ["0.625rem",  { lineHeight: "1rem"    }],
        xs:    ["0.6875rem", { lineHeight: "1.125rem" }],
        sm:    ["0.8125rem", { lineHeight: "1.25rem"  }],
        base:  ["0.875rem",  { lineHeight: "1.375rem" }],
        md:    ["0.9375rem", { lineHeight: "1.5rem"   }],
        lg:    ["1rem",      { lineHeight: "1.625rem" }],
        xl:    ["1.125rem",  { lineHeight: "1.75rem"  }],
        "2xl": ["1.25rem",   { lineHeight: "1.875rem" }],
        "3xl": ["1.5rem",    { lineHeight: "2rem"     }],
        "4xl": ["2rem",      { lineHeight: "2.5rem"   }],
      },

      /* ── Border radius ────────────────────────────── */
      borderRadius: {
        "2xs": "var(--radius-xs)",
        xs:    "4px",
        sm:    "var(--radius-sm)",
        DEFAULT:"var(--radius-md)",
        md:    "var(--radius-md)",
        lg:    "var(--radius-lg)",
        xl:    "var(--radius-xl)",
        pill:  "var(--radius-pill)",
      },

      /* ── Shadows ──────────────────────────────────── */
      boxShadow: {
        xs:   "var(--shadow-xs)",
        sm:   "var(--shadow-sm)",
        DEFAULT:"var(--shadow-md)",
        md:   "var(--shadow-md)",
        lg:   "var(--shadow-lg)",
        xl:   "var(--shadow-xl)",
      },

      /* ── Layout ───────────────────────────────────── */
      width: {
        sidebar: "var(--sidebar-width)",
        "sidebar-sm": "var(--sidebar-collapsed-width)",
      },
      height: {
        header: "var(--header-height)",
      },

      /* ── Transitions ──────────────────────────────── */
      transitionDuration: {
        fast: "120ms",
        base: "200ms",
        slow: "350ms",
      },

      /* ── Spacing ──────────────────────────────────── */
      spacing: {
        4.5: "1.125rem",
        5.5: "1.375rem",
        13: "3.25rem",
        15: "3.75rem",
        18: "4.5rem",
      },
    },
  },
  plugins: [],
};

export default config;
