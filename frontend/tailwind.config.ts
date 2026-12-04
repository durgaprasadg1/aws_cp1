import type { Config } from "tailwindcss";
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: { extend: {
    colors: { lav: "#176B52", mist: "#F5F3EB", olive: "#A3B18A", ink: "#202820" },
    fontFamily: { serif: ['"Playfair Display"', "Georgia", "serif"], sans: ['"DM Sans"', "Arial", "sans-serif"] },
    fontSize: { base: ["1rem", "1.55rem"], sm: ["0.875rem", "1.35rem"], lg: ["1.125rem", "1.65rem"], xl: ["1.25rem", "1.8rem"], "2xl": ["1.5rem", "2rem"] }
  } },
  plugins: [],
} satisfies Config;
