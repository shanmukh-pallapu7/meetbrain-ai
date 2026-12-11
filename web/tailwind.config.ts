import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#08090d",
        accent: "#8177ff",
      },
    },
  },
  plugins: [],
};

export default config;
