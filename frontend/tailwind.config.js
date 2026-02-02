/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{vue,js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        'osint-primary': '#3B82F6',      // Blue
        'osint-secondary': '#10B981',    // Green
        'osint-accent': '#8B5CF6',       // Purple
        'osint-warning': '#F59E0B',      // Amber
        'osint-danger': '#EF4444',       // Red
        'osint-dark': '#1E293B',         // Slate 800
        'osint-darker': '#0F172A',       // Slate 900
        'osint-light': '#F1F5F9',        // Slate 100
      },
      fontFamily: {
        'mono': ['JetBrains Mono', 'Fira Code', 'monospace'],
        'sans': ['Inter', 'system-ui', 'sans-serif'],
      },
      animation: {
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
      },
    },
  },
  plugins: [],
}
