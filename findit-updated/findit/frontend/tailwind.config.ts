import type { Config } from "tailwindcss";
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: { extend: {
    colors: { lav: "var(--teal-soft)", mist: "var(--page)", olive: "var(--line)", ink: "var(--text)" },
    fontFamily: { serif: ["Inter", "ui-sans-serif", "system-ui"], sans: ["Inter", "ui-sans-serif", "system-ui"] },
    fontSize: { base: ["1rem", "1.6rem"], sm: [".875rem", "1.4rem"], lg: ["1.125rem", "1.7rem"], xl: ["1.35rem", "1.9rem"], "2xl": ["1.7rem", "2.2rem"] }
  } }, plugins: [],
} satisfies Config;
