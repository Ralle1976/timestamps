/**
 * Main Entry Point
 * Application initialization and rendering
 */

import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';
// Optical UI variants; must directly follow index.css.
import './theme/uiVariants.css';
// Material rules of the opt-in variant "brushed_graphite"; must follow index.css.
import './theme/brushedGraphite.css';
import './theme/planerFarben.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
