import type { Config } from "tailwindcss";
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: { extend: {
    colors: { lav: "#C8A2C8", mist: "#F2F7F2", olive: "#C2B97F", ink: "#1d1b26" },
    fontFamily: { serif: ['"Times New Roman"', "Times", "serif"], sans: ['"Times New Roman"', "Times", "serif"] },
    fontSize: { base: ["1.125rem", "1.7rem"], sm: ["1rem", "1.5rem"], lg: ["1.3rem", "1.8rem"], xl: ["1.6rem", "2rem"], "2xl": ["2rem", "2.4rem"] }
  } },
  plugins: [],
} satisfies Config;
