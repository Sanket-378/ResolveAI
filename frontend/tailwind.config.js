/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: { ink: "#102a43", mist: "#f2f7fb", teal: "#0f766e" },
    },
  },
  plugins: [],
};

