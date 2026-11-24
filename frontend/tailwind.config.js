/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: {
          50: '#f5f7ff',
          100: '#e9edff',
          200: '#d3dbff',
          300: '#b3c0ff',
          400: '#8b9cfb',
          500: '#6676f1',
          600: '#4f5ce0',
          700: '#4149bd',
          800: '#373d99',
          900: '#313679',
        },
        mint: {
          50: '#eefdf6',
          100: '#d6f9e7',
          200: '#b0f0d1',
          300: '#7ce3b5',
          400: '#47ce95',
          500: '#25b47c',
          600: '#189164',
          700: '#147451',
          800: '#135c43',
          900: '#104c39',
        },
      },
      fontFamily: {
        sans: ['Inter', 'Segoe UI', 'system-ui', '-apple-system', 'sans-serif'],
      },
      boxShadow: {
        soft: '0 10px 40px -12px rgba(30, 41, 90, 0.18)',
        card: '0 4px 24px -8px rgba(30, 41, 90, 0.15)',
      },
      borderRadius: {
        '2xl': '1.25rem',
        '3xl': '1.75rem',
      },
    },
  },
  plugins: [],
}
