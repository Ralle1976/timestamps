/**
 * FotoAnnotationEditor — Touch- & Maus-faehiger Canvas-Editor fuer Baustellenfotos.
 * Unterstuetzt Pfeil, Kreis/Rechteck, Freihand, Text und irreversible DSGVO-Schwaerzung.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowUpRight,
  Circle,
  EyeOff,
  PenTool,
  RotateCcw,
  Save,
  ShieldCheck,
  Square,
  Type,
  X,
} from 'lucide-react';
import { Button } from '../common';

type ToolKind = 'arrow' | 'rect' | 'circle' | 'pen' | 'text' | 'redact';

interface Shape {
  tool: ToolKind;
  color: string;
  points: { x: number; y: number }[];
  text?: string;
}

interface Props {
  imageUrl: string;
  dateiName: string;
  rawSha256: string;
  busy?: boolean;
  onSave: (payload: {
    rendered_png_base64: string;
    annotation_json: Record<string, unknown>;
    enthaelt_schwaerzung: boolean;
  }) => Promise<void>;
  onClose: () => void;
}

export const FotoAnnotationEditor: React.FC<Props> = ({
  imageUrl,
  dateiName,
  rawSha256,
  busy = false,
  onSave,
  onClose,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const imgRef = useRef<HTMLImageElement | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [tool, setTool] = useState<ToolKind>('arrow');
  const [shapes, setShapes] = useState<Shape[]>([]);
  const [activeShape, setActiveShape] = useState<Shape | null>(null);
  const [textInput, setTextInput] = useState('Mangel / Hinweis');

  useEffect(() => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      imgRef.current = img;
      setLoaded(true);
    };
    img.src = imageUrl;
  }, [imageUrl]);

  const redraw = useCallback(
    (list: Shape[], current: Shape | null) => {
      const canvas = canvasRef.current;
      const img = imgRef.current;
      if (!canvas || !img) return;
      const maxW = 900;
      const scale = img.naturalWidth > maxW ? maxW / img.naturalWidth : 1;
      const w = Math.max(320, Math.round(img.naturalWidth * scale));
      const h = Math.max(220, Math.round(img.naturalHeight * scale));
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
      }
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      ctx.clearRect(0, 0, w, h);
      ctx.drawImage(img, 0, 0, w, h);

      const drawAll = current ? [...list, current] : list;
      for (const s of drawAll) {
        if (s.points.length === 0) continue;
        const p0 = s.points[0];
        const p1 = s.points[s.points.length - 1];
        ctx.save();
        ctx.lineWidth = Math.max(3, Math.round(w / 220));
        ctx.strokeStyle = s.color;
        ctx.fillStyle = s.color;
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';

        if (s.tool === 'redact') {
          const rx = Math.min(p0.x, p1.x);
          const ry = Math.min(p0.y, p1.y);
          const rw = Math.max(12, Math.abs(p1.x - p0.x));
          const rh = Math.max(12, Math.abs(p1.y - p0.y));
          ctx.fillStyle = '#0F172A';
          ctx.fillRect(rx, ry, rw, rh);
          ctx.strokeStyle = '#FFFFFF';
          ctx.lineWidth = 1.5;
          ctx.strokeRect(rx, ry, rw, rh);
        } else if (s.tool === 'rect') {
          ctx.strokeRect(
            Math.min(p0.x, p1.x),
            Math.min(p0.y, p1.y),
            Math.abs(p1.x - p0.x),
            Math.abs(p1.y - p0.y)
          );
        } else if (s.tool === 'circle') {
          const cx = (p0.x + p1.x) / 2;
          const cy = (p0.y + p1.y) / 2;
          const rx = Math.max(4, Math.abs(p1.x - p0.x) / 2);
          const ry = Math.max(4, Math.abs(p1.y - p0.y) / 2);
          ctx.beginPath();
          ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
          ctx.stroke();
        } else if (s.tool === 'arrow') {
          const head = Math.max(12, w / 42);
          const angle = Math.atan2(p1.y - p0.y, p1.x - p0.x);
          ctx.beginPath();
          ctx.moveTo(p0.x, p0.y);
          ctx.lineTo(p1.x, p1.y);
          ctx.lineTo(
            p1.x - head * Math.cos(angle - Math.PI / 6),
            p1.y - head * Math.sin(angle - Math.PI / 6)
          );
          ctx.moveTo(p1.x, p1.y);
          ctx.lineTo(
            p1.x - head * Math.cos(angle + Math.PI / 6),
            p1.y - head * Math.sin(angle + Math.PI / 6)
          );
          ctx.stroke();
        } else if (s.tool === 'pen') {
          ctx.beginPath();
          ctx.moveTo(p0.x, p0.y);
          for (let i = 1; i < s.points.length; i += 1) {
            ctx.lineTo(s.points[i].x, s.points[i].y);
          }
          ctx.stroke();
        } else if (s.tool === 'text' && s.text) {
          const fontSize = Math.max(15, Math.round(w / 38));
          ctx.font = `bold ${fontSize}px sans-serif`;
          const metrics = ctx.measureText(s.text);
          ctx.fillStyle = 'rgba(28, 27, 24, 0.88)';
          ctx.fillRect(p0.x - 4, p0.y - fontSize, metrics.width + 10, fontSize + 8);
          ctx.fillStyle = '#FFFFFF';
          ctx.fillText(s.text, p0.x + 1, p0.y - 2);
        }
        ctx.restore();
      }
    },
    []
  );

  useEffect(() => {
    if (loaded) redraw(shapes, activeShape);
  }, [loaded, shapes, activeShape, redraw]);

  const toCanvasCoords = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current!;
    const rect = canvas.getBoundingClientRect();
    return {
      x: ((e.clientX - rect.left) / rect.width) * canvas.width,
      y: ((e.clientY - rect.top) / rect.height) * canvas.height,
    };
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLCanvasElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId);
    const pt = toCanvasCoords(e);
    if (tool === 'text') {
      const label = textInput.trim() || 'Hinweis';
      setShapes((prev) => [...prev, { tool: 'text', color: '#FFFFFF', points: [pt], text: label }]);
      return;
    }
    const color = tool === 'redact' ? '#0F172A' : '#DC2626';
    setActiveShape({ tool, color, points: [pt] });
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!activeShape) return;
    const pt = toCanvasCoords(e);
    setActiveShape((prev) => {
      if (!prev) return null;
      if (prev.tool === 'pen') {
        return { ...prev, points: [...prev.points, pt] };
      }
      return { ...prev, points: [prev.points[0], pt] };
    });
  };

  const handlePointerUp = () => {
    if (!activeShape) return;
    setShapes((prev) => [...prev, activeShape]);
    setActiveShape(null);
  };

  const hasRedaction = shapes.some((s) => s.tool === 'redact');

  const handleSave = async () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const dataUrl = canvas.toDataURL('image/png');
    await onSave({
      rendered_png_base64: dataUrl,
      annotation_json: {
        version: 1,
        tools: shapes.map((s) => s.tool),
        count: shapes.length,
        has_redaction: hasRedaction,
      },
      enthaelt_schwaerzung: hasRedaction,
    });
  };

  const tools: { id: ToolKind; label: string; icon: React.ReactNode }[] = [
    { id: 'arrow', label: 'Pfeil', icon: <ArrowUpRight className="h-4 w-4" /> },
    { id: 'rect', label: 'Rechteck', icon: <Square className="h-4 w-4" /> },
    { id: 'circle', label: 'Kreis', icon: <Circle className="h-4 w-4" /> },
    { id: 'pen', label: 'Stift', icon: <PenTool className="h-4 w-4" /> },
    { id: 'text', label: 'Text', icon: <Type className="h-4 w-4" /> },
    { id: 'redact', label: 'DSGVO-Schwärzen', icon: <EyeOff className="h-4 w-4" /> },
  ];

  return (
    <div
      data-testid="foto-annotation-editor"
      className="space-y-3 rounded-lg border border-ink-border bg-surface p-4 shadow-md"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ink-border pb-3">
        <div>
          <h3 className="text-sm font-bold text-ink">
            Foto markieren &amp; DSGVO-schwärzen: {dateiName}
          </h3>
          <p className="flex items-center gap-1 text-[11px] text-success-600">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Original erhalten (GoBD · SHA-256: {rawSha256.slice(0, 12)})
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded p-1.5 text-ink-muted hover:bg-surface-sunken"
          aria-label="Editor schließen"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Werkzeugleiste */}
      <div className="flex flex-wrap items-center gap-1.5">
        {tools.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTool(t.id)}
            aria-pressed={tool === t.id}
            data-testid={`tool-${t.id}`}
            className={`inline-flex min-h-[38px] items-center gap-1.5 rounded border px-2.5 py-1 text-xs font-semibold transition-colors ${
              tool === t.id
                ? t.id === 'redact'
                  ? 'border-[#0F172A] bg-[#0F172A] text-white'
                  : 'border-primary-600 bg-primary-600 text-primary-contrast'
                : 'border-ink-border bg-surface-canvas text-ink hover:bg-surface-sunken'
            }`}
          >
            {t.icon}
            {t.label}
          </button>
        ))}

        {tool === 'text' && (
          <input
            type="text"
            value={textInput}
            onChange={(e) => setTextInput(e.target.value)}
            maxLength={60}
            placeholder="Text-Label eingeben"
            className="min-h-[38px] rounded border border-ink-strong/60 bg-surface px-2.5 py-1 text-xs text-ink"
          />
        )}

        <Button
          variant="ghost"
          size="sm"
          disabled={shapes.length === 0}
          onClick={() => setShapes((prev) => prev.slice(0, -1))}
        >
          <RotateCcw className="me-1 h-3.5 w-3.5" />
          Rückgängig
        </Button>
      </div>

      {hasRedaction && (
        <div className="rounded border border-ink-strong/40 bg-surface-sunken px-3 py-2 text-xs text-ink">
          <strong>DSGVO-Schutz aktiv:</strong> Geschwärzte Bereiche werden fest in die Vorschau
          eingebrannt; Feldrollen können danach das ungeschwärzte Rohbild nicht mehr abrufen.
        </div>
      )}

      <div className="overflow-hidden rounded border border-ink-border bg-surface-sunken text-center">
        <canvas
          ref={canvasRef}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
          style={{ touchAction: 'none' }}
          className="mx-auto max-h-[460px] w-auto max-w-full cursor-crosshair"
        />
      </div>

      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="ghost" size="sm" onClick={onClose}>
          Abbrechen
        </Button>
        <Button
          variant="primary"
          size="sm"
          disabled={busy || shapes.length === 0}
          isLoading={busy}
          onClick={() => void handleSave()}
          data-testid="save-annotation-btn"
        >
          <Save className="me-1.5 h-4 w-4" />
          Markierung / Schwärzung speichern
        </Button>
      </div>
    </div>
  );
};
