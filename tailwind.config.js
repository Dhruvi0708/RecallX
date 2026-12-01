/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: { recallx: { ink: '#292a22', moss: '#a9c968', paper: '#f4f3ef' } },
    },
  },
  plugins: [],
}
