/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          green: '#166534',
          hover: '#14532D',
          light: '#DCFCE7',
          orange: '#F59E0B',
          orangeLight: '#FEF3C7',
          bg: '#F8FAF7',
          card: '#FFFFFF',
          text: '#17211B',
          muted: '#667085',
          success: '#15803D',
          warning: '#D97706',
          error: '#DC2626',
          border: '#E5E7EB',
        },
      },
      fontFamily: {
        sans: ['Inter', 'Manrope', 'system-ui', '-apple-system', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
