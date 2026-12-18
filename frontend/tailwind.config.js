/** Tokens come from DESIGN.md (see Channel_Design_System.md). */
/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    screens: {
      xs: '480px',
      sm: '576px',
      md: '768px',
      lg: '1025px',
      xl: '1200px',
      '2xl': '1440px',
    },
    extend: {
      colors: {
        primary: { DEFAULT: '#011E41', hover: '#002A5C', pressed: '#03183F' },
        secondary: '#002855',
        tint: { DEFAULT: '#DFE7EA', subtle: '#DFE7EA40' },
        sticky: '#EAEEF2',
        muted: '#F6F6F6',
        table: '#EFF2F3',
        'text-muted': '#596B86',
        'text-subtle': '#6B7280',
        'text-strong': '#1F2937',
        hair: '#D1D3D3',
        error: { DEFAULT: '#FE392E', wash: '#FE392E0D' },
        selected: '#295BDD',
        success: '#009561',
        scrim: '#64656899',
      },
      fontFamily: { sans: ['"Electrolux Sans"', 'Roboto', 'Arial', 'sans-serif'] },
      borderRadius: { xs: '2px', DEFAULT: '2px', sm: '2px', md: '2px', lg: '2px' },
      maxWidth: { page: '1180px' },
      minHeight: { control: '42px', crew: '55px' },
      boxShadow: { dialog: '0 7px 55px rgba(1,30,65,.1)' },
    },
  },
  plugins: [],
};
