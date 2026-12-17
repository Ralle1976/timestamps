// Theme switch of the API sandbox. index.html pre-paints data-theme before the first
// paint; this script keeps the meta tag and the ARIA state in sync and handles the
// click. Same storage key and precedence as frontend/src/theme/context.ts.
(() => {
  'use strict';

  const STORAGE_KEY = 'timestamps_color_mode';

  function getStoredColorMode() {
    let stored = null;
    try {
      stored = window.localStorage.getItem(STORAGE_KEY);
    } catch {
      // storage blocked (privacy mode): the OS scheme decides
    }
    if (stored === 'dark' || stored === 'light') {
      return stored;
    }
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }

  function setStoredColorMode(mode) {
    try {
      window.localStorage.setItem(STORAGE_KEY, mode);
    } catch {
      // ignore storage quota / privacy mode errors
    }
  }

  // Canvas color in dark mode, accent color in light mode (same as the main app).
  const THEME_META_COLORS = { dark: '#14161A', light: '#C2410C' };
  const THEME_TOGGLE_TITLES = {
    light: 'Auf Nachtschicht-Dark-Mode wechseln',
    dark: 'Auf helles Design wechseln',
  };

  // Icons and label emphasis are driven by CSS from [data-theme]; only ARIA state lives here.
  function applyColorMode(mode) {
    document.documentElement.setAttribute('data-theme', mode);
    document.documentElement.style.colorScheme = mode;
    const metaTheme = document.querySelector('meta[name="theme-color"]');
    if (metaTheme) {
      metaTheme.setAttribute('content', THEME_META_COLORS[mode]);
    }
    const toggle = document.getElementById('theme-toggle');
    if (toggle) {
      toggle.setAttribute('aria-pressed', mode === 'dark' ? 'true' : 'false');
      toggle.setAttribute('title', THEME_TOGGLE_TITLES[mode]);
    }
  }

  applyColorMode(getStoredColorMode());

  const toggle = document.getElementById('theme-toggle');
  if (toggle) {
    toggle.addEventListener('click', () => {
      const nextMode = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      setStoredColorMode(nextMode);
      applyColorMode(nextMode);
    });
  }
})();
