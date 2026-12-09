import type { Config } from "tailwindcss";

// All colours come from CSS variables (styles/tokens.css) so both themes share one class set.
const v = (name: string) => `rgb(var(--${name}) / <alpha-value>)`;

export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  darkMode: ["class", '[data-theme="dark"]'],
  theme: {
    screens: { sm: "640px", lg: "1024px", xl: "1280px" },
    extend: {
      colors: {
        bg: v("bg"), surface: v("surface"), sunken: v("sunken"), line: v("line"),
        ink: v("ink"), muted: v("muted"), faint: v("faint"),
        accent: v("accent"), "accent-ink": v("accent-ink"), "on-accent": v("on-accent"),
        lantern: v("lantern"), positive: v("positive"), negative: v("negative"), warning: v("warning"), info: v("info"),
        s1: v("s1"), s2: v("s2"), s3: v("s3"), c0: v("c0"), c1: v("c1"), c2: v("c2"), c3: v("c3"),
      },
      fontFamily: {
        display: ["'Commissioner Variable'", "system-ui", "sans-serif"],
        sans: ["'Commissioner Variable'", "system-ui", "sans-serif"],
      },
      fontSize: {
        // modular scale 1.25 on 16px (Bringhurst: few sizes, used consistently)
        xs: ["0.75rem", { lineHeight: "1.1rem" }],
        sm: ["0.875rem", { lineHeight: "1.3rem" }],
        base: ["1rem", { lineHeight: "1.55rem" }],
        lg: ["1.25rem", { lineHeight: "1.75rem" }],
        xl: ["1.5625rem", { lineHeight: "2rem" }],
        "2xl": ["1.953rem", { lineHeight: "2.35rem" }],
        "3xl": ["2.441rem", { lineHeight: "2.75rem" }],
        "4xl": ["3.815rem", { lineHeight: "3.9rem" }],
        "5xl": ["4.768rem", { lineHeight: "4.6rem" }],
      },
      borderRadius: { sm: "4px", DEFAULT: "8px", md: "12px", lg: "18px", xl: "26px", pill: "999px" },
      boxShadow: { lift: "0 1px 2px rgb(var(--shadow) / .06), 0 12px 28px -18px rgb(var(--shadow) / .35)",
                   card: "0 1px 0 rgb(var(--line) / .9)" },
      transitionTimingFunction: { tide: "cubic-bezier(.22,.8,.24,1)" },
      transitionDuration: { fast: "150ms", base: "220ms", slow: "420ms" },
      maxWidth: { page: "1200px" },
    },
  },
  safelist: ["bg-s1", "bg-s2", "bg-s3"],
  plugins: [],
} satisfies Config;
