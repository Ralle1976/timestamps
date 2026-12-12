// Without this file Vite does not run Tailwind: the stylesheet leaves the
// build as an unprocessed copy of the source and the app has no design.
export default {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
};
