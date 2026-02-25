import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background:    "hsl(var(--background))",
        surface:       "hsl(var(--surface))",
        "surface-elevated": "hsl(var(--surface-elevated))",
        border:        "hsl(var(--border))",
        "text-primary":   "hsl(var(--text-primary))",
        "text-secondary": "hsl(var(--text-secondary))",
        "text-muted":     "hsl(var(--text-muted))",
        accent:        "hsl(var(--accent))",
        success:       "hsl(var(--success))",
        warning:       "hsl(var(--warning))",
        error:         "hsl(var(--error))",
      },
      fontSize: {
        "2xs": ["10px", { lineHeight: "1.4" }],
        "3xs": ["9px",  { lineHeight: "1.3" }],
      },
      fontFamily: {
        sans: ["system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "monospace"],
      },
    },
  },
  plugins: [],
};
export default config;
