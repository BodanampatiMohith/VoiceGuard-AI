/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          900: '#0F1623',
          800: '#161E2E',
          700: '#1E2A3D',
          600: '#243348',
        },
        brand: {
          blue: '#3B82F6',
          'blue-dark': '#2563EB',
        }
      },
    },
  },
  plugins: [],
}
