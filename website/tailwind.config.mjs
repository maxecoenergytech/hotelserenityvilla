/** @type {import('tailwindcss').Config} */
export default {
  content: ['./src/**/*.{astro,html,js,jsx,md,mdx,svelte,ts,tsx,vue}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        forest: {
          DEFAULT: '#1B4332',
          light: '#2D6A4F',
          mint: '#52B788',
          pale: '#D8F3DC',
          dark: '#0F291E',
        },
        cream: {
          DEFAULT: '#FAF8F5',
          warm: '#F3EFEA',
          card: '#FFFFFF',
          dark: '#111613',
          darkCard: '#19211D',
        },
        ink: {
          DEFAULT: '#1C241F',
          muted: '#526057',
          light: '#F4F2ED',
          lightMuted: '#B8C4BC',
        },
      },
      fontFamily: {
        serif: ['"Playfair Display"', 'Georgia', 'Cambria', '"Times New Roman"', 'serif'],
        sans: ['"Plus Jakarta Sans"', 'system-ui', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
