/**
 * Hinweis-Toaster — liegt unter dem Header, damit mehrzeilige Hinweise (z. B.
 * die Uhrzeit-Abweichung beim Stempeln) dessen Buttons nicht verdecken.
 * Abstand: --toaster-hinweis-top (index.css).
 */

import React from 'react';
import { Toaster } from 'react-hot-toast';
import { HINWEIS_TOASTER_ID } from '../components/time/clockDriftToast';

export const HinweisToaster: React.FC = () => (
  <Toaster
    toasterId={HINWEIS_TOASTER_ID}
    position="top-right"
    containerStyle={{ top: 'var(--toaster-hinweis-top)' }}
    toastOptions={{ style: { background: '#363636', color: '#fff' } }}
  />
);
