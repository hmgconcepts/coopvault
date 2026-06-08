/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        coop: {
          navy:    "#0f1f3d",
          gold:    "#c9a84c",
          cream:   "#f5f0e8",
          green:   "#1a6b4a",
          red:     "#b83232",
          muted:   "#6b7280",
          border:  "#e5ddd0",
        }
      },
      fontFamily: {
        display: ['"Playfair Display"', 'Georgia', 'serif'],
        body:    ['"Source Sans 3"', 'sans-serif'],
        mono:    ['"JetBrains Mono"', 'monospace'],
      },
    },
  },
  plugins: [],
}
