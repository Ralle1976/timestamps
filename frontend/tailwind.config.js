/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // DESIGN.md v3 — TimeStamps (Dynamic tenant themes + Light/Dark via --zr-*)
        background: 'rgb(var(--zr-canvas-rgb) / <alpha-value>)',
        foreground: 'rgb(var(--zr-text-rgb) / <alpha-value>)',
        // Neutral frame tokens: a saas_modern glass surface supplies --zr-frame (src/theme/uiVariants.css)
        border: 'rgb(var(--zr-border-rgb) / <alpha-value>)',
        scrim: 'var(--zr-scrim)',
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
          100: 'rgb(var(--zr-accent-100-rgb) / <alpha-value>)',
          200: 'rgb(var(--zr-accent-200-rgb) / <alpha-value>)',
          300: 'rgb(var(--zr-accent-300-rgb) / <alpha-value>)',
          400: 'rgb(var(--zr-accent-400-rgb) / <alpha-value>)',
          500: 'rgb(var(--zr-accent-500-rgb) / <alpha-value>)',
          600: 'rgb(var(--zr-accent-rgb) / <alpha-value>)',
          700: 'rgb(var(--zr-accent-hover-rgb) / <alpha-value>)',
          800: 'rgb(var(--zr-accent-800-rgb) / <alpha-value>)',
          900: 'rgb(var(--zr-accent-900-rgb) / <alpha-value>)',
          contrast: 'rgb(var(--zr-accent-contrast-rgb) / <alpha-value>)',
          ink: 'rgb(var(--zr-accent-text-rgb) / <alpha-value>)',
        },
        success: {
          50: 'rgb(var(--zr-success-subtle-rgb) / <alpha-value>)',
          500: '#16A34A',
          600: 'rgb(var(--zr-success-rgb) / <alpha-value>)',
          contrast: 'rgb(var(--zr-success-contrast-rgb) / <alpha-value>)',
        },
        warning: {
          50: 'rgb(var(--zr-warning-subtle-rgb) / <alpha-value>)',
          500: '#CA8A04',
          600: 'rgb(var(--zr-warning-rgb) / <alpha-value>)',
          contrast: 'rgb(var(--zr-warning-contrast-rgb) / <alpha-value>)',
        },
        danger: {
          50: 'rgb(var(--zr-danger-subtle-rgb) / <alpha-value>)',
          500: '#DC2626',
          600: 'rgb(var(--zr-danger-rgb) / <alpha-value>)',
          contrast: 'rgb(var(--zr-danger-contrast-rgb) / <alpha-value>)',
        },
        // Planer 2.0: Auftragspalette und Unterlast-Text (theme/planerFarben.css)
        plan: {
          1: 'rgb(var(--zr-plan-1-rgb) / <alpha-value>)',
          2: 'rgb(var(--zr-plan-2-rgb) / <alpha-value>)',
          3: 'rgb(var(--zr-plan-3-rgb) / <alpha-value>)',
          4: 'rgb(var(--zr-plan-4-rgb) / <alpha-value>)',
          5: 'rgb(var(--zr-plan-5-rgb) / <alpha-value>)',
          6: 'rgb(var(--zr-plan-6-rgb) / <alpha-value>)',
          under: 'rgb(var(--zr-plan-under-rgb) / <alpha-value>)',
        },
      },
      // Frame colors only: a saas_modern glass surface supplies --zr-frame
      // (src/theme/uiVariants.css). bg-/text-/ring- uses of the same tokens keep the plain value.
      borderColor: {
        border: 'var(--zr-frame, rgb(var(--zr-border-rgb) / <alpha-value>))',
        ink: {
          border: 'var(--zr-frame, rgb(var(--zr-border-rgb) / <alpha-value>))',
          strong: 'var(--zr-frame, rgb(var(--zr-border-strong-rgb) / <alpha-value>))',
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
