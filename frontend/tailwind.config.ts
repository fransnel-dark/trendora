import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0B0E16",        // fond principal
        surface: "#151A28",    // cartes
        surface2: "#1C2233",   // cartes survolées
        line: "#252C40",       // bordures
        ink_text: "#E6E9F2",   // texte principal
        muted: "#8A93A8",      // texte secondaire
        brand: "#7C5CFF",      // violet — identité
        heat1: "#FFB020",      // dégradé "chaud" (produit gagnant)
        heat2: "#FF5C7A",
        good: "#2DD4A7",       // positif
      },
      fontFamily: {
        display: ["var(--font-display)", "system-ui", "sans-serif"],
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
export default config;
