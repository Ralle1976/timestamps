/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // DESIGN.md v2 (Handwerk-/Bau-Cockpit: Warmes Papier + Graphit + Safety-Orange, Light & Dark via --zr-*)
        background: 'rgb(var(--zr-canvas-rgb) / <alpha-value>)',
        foreground: 'rgb(var(--zr-text-rgb) / <alpha-value>)',
        border: 'rgb(var(--zr-border-rgb) / <alpha-value>)',
        surface: {
          DEFAULT: 'rgb(var(--zr-surface-rgb) / <alpha-value>)',
          sunken: 'rgb(var(--zr-surface-sunken-rgb) / <alpha-value>)',
          canvas: 'rgb(var(--zr-canvas-rgb) / <alpha-value>)',
        },
        ink: {
          DEFAULT: 'rgb(var(--zr-text-rgb) / <alpha-value>)',
          muted: 'rgb(var(--zr-text-muted-rgb) / <alpha-value>)',
          border: 'rgb(var(--zr-border-rgb) / <alpha-value>)',
          strong: 'rgb(var(--zr-border-strong-rgb) / <alpha-value>)',
        },
        primary: {
          50: 'rgb(var(--zr-accent-subtle-rgb) / <alpha-value>)',
          100: '#FCE0CE',
          200: '#F8BE9B',
          300: '#F29662',
          400: '#EA6F2E',
          500: '#D95312',
          600: 'rgb(var(--zr-accent-rgb) / <alpha-value>)',
          700: 'rgb(var(--zr-accent-hover-rgb) / <alpha-value>)',
          800: '#7C2D12',
          900: '#431407',
        },
        success: {
          50: 'rgb(var(--zr-success-subtle-rgb) / <alpha-value>)',
          500: '#16A34A',
          600: 'rgb(var(--zr-success-rgb) / <alpha-value>)',
        },
        warning: {
          50: 'rgb(var(--zr-warning-subtle-rgb) / <alpha-value>)',
          500: '#CA8A04',
          600: 'rgb(var(--zr-warning-rgb) / <alpha-value>)',
        },
        danger: {
          50: 'rgb(var(--zr-danger-subtle-rgb) / <alpha-value>)',
          500: '#DC2626',
          600: 'rgb(var(--zr-danger-rgb) / <alpha-value>)',
        },
      },
      fontFamily: {
        sans: ['Barlow', 'Segoe UI', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      boxShadow: {
        'sm': '0 1px 2px 0 rgba(28, 27, 24, 0.06)',
        'DEFAULT': '0 1px 2px 0 rgba(28, 27, 24, 0.06)',
        'md': '0 2px 6px -1px rgba(28, 27, 24, 0.08)',
        'lg': '0 8px 20px -4px rgba(28, 27, 24, 0.12)',
        'card': '0 1px 2px rgba(28, 27, 24, 0.06)',
      },
    },
  },
  plugins: [],
};
