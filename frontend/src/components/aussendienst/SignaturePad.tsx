/**
 * SignaturePad Component (MS 14)
 * Touch-/Maus-Signaturpad auf Canvas, exportiert als PNG data-URL für den
 * digitalen Regiebericht. Signatur bleibt im Browser; zum Server geht nur
 * das PNG (der Signatur-Zeitpunkt kommt serverseitig).
 */

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Eraser } from 'lucide-react';

interface SignaturePadProps {
  /** Wird bei jeder Änderung mit der PNG data-URL (oder '' wenn leer) aufgerufen. */
  onChange: (dataUrl: string) => void;
  disabled?: boolean;
}

const PAD_BREITE = 400;
const PAD_HOEHE = 160;
const LINIEN_FARBE = '#111827';

export const SignaturePad: React.FC<SignaturePadProps> = ({ onChange, disabled = false }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const zeichnetRef = useRef(false);
  const hatTinteRef = useRef(false);
  const [hatTinte, setHatTinte] = useState(false);

  const contextHolen = useCallback((): CanvasRenderingContext2D | null => {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const ctx = canvas.getContext('2d');
    if (!ctx) return null;
    ctx.lineWidth = 2;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.strokeStyle = LINIEN_FARBE;
    return ctx;
  }, []);

  // Weisse Grundfläche einmalig füllen (PNG-Hintergrund sonst transparent).
  useEffect(() => {
    const ctx = contextHolen();
    const canvas = canvasRef.current;
    if (!ctx || !canvas) return;
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
  }, [contextHolen]);

  const position = (event: React.PointerEvent<HTMLCanvasElement>): { x: number; y: number } => {
    const canvas = canvasRef.current;
    if (!canvas) return { x: 0, y: 0 };
    const rect = canvas.getBoundingClientRect();
    return {
      x: ((event.clientX - rect.left) / rect.width) * PAD_BREITE,
      y: ((event.clientY - rect.top) / rect.height) * PAD_HOEHE,
    };
  };

  const start = (event: React.PointerEvent<HTMLCanvasElement>) => {
    if (disabled || !event.isPrimary) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    const ctx = contextHolen();
    const { x, y } = position(event);
    ctx?.beginPath();
    ctx?.moveTo(x, y);
    zeichnetRef.current = true;
  };

  const zieht = (event: React.PointerEvent<HTMLCanvasElement>) => {
    if (disabled || !zeichnetRef.current) return;
    const ctx = contextHolen();
    const { x, y } = position(event);
    if (!ctx) return;
    ctx.lineTo(x, y);
    ctx.stroke();
    if (!hatTinteRef.current) {
      hatTinteRef.current = true;
      setHatTinte(true);
    }
  };

  const stop = () => {
    if (!zeichnetRef.current) return;
    zeichnetRef.current = false;
    const canvas = canvasRef.current;
    if (hatTinteRef.current && canvas) {
      onChange(canvas.toDataURL('image/png'));
    }
  };

  const leeren = () => {
    const ctx = contextHolen();
    const canvas = canvasRef.current;
    if (!ctx || !canvas) return;
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    hatTinteRef.current = false;
    setHatTinte(false);
    onChange('');
  };

  return (
    <div>
      <canvas
        ref={canvasRef}
        width={PAD_BREITE}
        height={PAD_HOEHE}
        aria-label="Signaturfeld"
        role="img"
        data-testid="signature-pad"
        onPointerDown={start}
        onPointerMove={zieht}
        onPointerUp={stop}
        onPointerCancel={stop}
        onPointerLeave={stop}
        className={
          'w-full max-w-md touch-none rounded-lg border border-ink-border bg-surface' +
          (disabled ? ' cursor-not-allowed opacity-50' : ' cursor-crosshair')
        }
      />
      <div className="mt-2 flex items-center justify-between">
        <p className="text-xs text-ink-muted">
          {hatTinte ? 'Signatur erfasst.' : 'Mit Finger oder Maus im Feld unterschreiben.'}
        </p>
        <button
          type="button"
          onClick={leeren}
          disabled={disabled || !hatTinte}
          className="flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-ink-muted hover:bg-surface-sunken disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Eraser className="h-3.5 w-3.5" />
          Löschen
        </button>
      </div>
    </div>
  );
};
