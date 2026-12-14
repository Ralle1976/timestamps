/**
 * CanvasTexture-Renderer fuer die 3D/VR/AR Admin-Schaltzentrale (Wave 8A.5).
 * Zeichnet ausschließlich bei Datenänderung (0 Hz im Ruhezustand).
 */
import * as THREE from 'three';
import type { BoardResponse } from '../../services/planungstafelService';
import type { CockpitKpi } from '../../types';

export interface PortalDefinition {
  id: string;
  label: string;
  sublabel: string;
  route: string;
  accent: string;
}

export const VR_QUICK_PORTALS: PortalDefinition[] = [
  {
    id: 'auswertung',
    label: 'Auswertung & DATEV',
    sublabel: 'Arbeits- & Leistungsnachweise',
    route: '/auswertung',
    accent: '#C2410C',
  },
  {
    id: 'planer',
    label: 'Ressourcenplaner Pro',
    sublabel: 'Auslastung & Aufträge',
    route: '/planer',
    accent: '#0369A1',
  },
  {
    id: 'audit',
    label: 'GoBD-Audit & Doku',
    sublabel: 'Hash-Chain & Verfahren',
    route: '/audit',
    accent: '#047857',
  },
  {
    id: 'inbox',
    label: 'Konflikt-Inbox (D1)',
    sublabel: 'Pausen & Nachbearbeitung',
    route: '/inbox',
    accent: '#B45309',
  },
  {
    id: 'integrationen',
    label: 'API & Integrationen',
    sublabel: 'X-API-Key & Lohnexport',
    route: '/integrationen',
    accent: '#4338CA',
  },
  {
    id: 'hilfe',
    label: 'Hilfe & Rechtskompass',
    sublabel: 'EuGH / BAG / ArbZG',
    route: '/hilfe',
    accent: '#0F766E',
  },
];

function drawPanelFrame(
  ctx: CanvasRenderingContext2D,
  w: number,
  h: number,
  title: string,
  badge: string
) {
  ctx.fillStyle = '#0F172A';
  ctx.fillRect(0, 0, w, h);

  ctx.strokeStyle = '#334155';
  ctx.lineWidth = 6;
  ctx.strokeRect(8, 8, w - 16, h - 16);

  // Header strip
  ctx.fillStyle = '#1E293B';
  ctx.fillRect(14, 14, w - 28, 76);

  ctx.fillStyle = '#EA580C';
  ctx.fillRect(14, 86, w - 28, 4);

  ctx.fillStyle = '#F8FAFC';
  ctx.font = 'bold 30px system-ui, -apple-system, sans-serif';
  ctx.fillText(title, 34, 62);

  ctx.fillStyle = '#FDBA74';
  ctx.font = 'bold 20px system-ui, -apple-system, sans-serif';
  const badgeW = ctx.measureText(badge).width;
  ctx.fillText(badge, w - badgeW - 36, 60);
}

function drawStatTile(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  label: string,
  value: string,
  accent: string
) {
  ctx.fillStyle = '#1E293B';
  ctx.fillRect(x, y, w, h);
  ctx.fillStyle = accent;
  ctx.fillRect(x, y, 8, h);

  ctx.fillStyle = '#94A3B8';
  ctx.font = '600 18px system-ui, sans-serif';
  ctx.fillText(label, x + 22, y + 36);

  ctx.fillStyle = '#F8FAFC';
  ctx.font = 'bold 42px system-ui, sans-serif';
  ctx.fillText(value, x + 22, y + 92);
}

export function renderCenterKpiTexture(
  canvas: HTMLCanvasElement,
  kpi: CockpitKpi | null,
  errorText: string | null
): THREE.CanvasTexture {
  const ctx = canvas.getContext('2d')!;
  const w = canvas.width;
  const h = canvas.height;

  drawPanelFrame(ctx, w, h, 'TimeStamps · Admin-Schaltzentrale', 'LIVE DATEN');

  if (errorText) {
    ctx.fillStyle = '#7F1D1D';
    ctx.fillRect(36, 125, w - 72, 120);
    ctx.fillStyle = '#FECACA';
    ctx.font = 'bold 24px system-ui, sans-serif';
    ctx.fillText('Fehler beim Laden der Live-Kennzahlen:', 56, 175);
    ctx.font = '20px system-ui, sans-serif';
    ctx.fillText(errorText.slice(0, 68), 56, 214);
  } else if (!kpi) {
    ctx.fillStyle = '#94A3B8';
    ctx.font = '26px system-ui, sans-serif';
    ctx.fillText('Lade Mandanten-Kennzahlen aus /cockpit/kpi …', 40, 180);
  } else {
    const colW = (w - 110) / 3;
    const rowH = 122;
    drawStatTile(
      ctx,
      34,
      118,
      colW,
      rowH,
      'HEUTE IM DIENST / AKTIV',
      `${kpi.mitarbeiter.heute_im_dienst} / ${kpi.mitarbeiter.aktiv}`,
      '#38BDF8'
    );
    drawStatTile(
      ctx,
      55 + colW,
      118,
      colW,
      rowH,
      'OFFENE ANTRÄGE / KRANK',
      `${kpi.antraege.offen} / ${kpi.antraege.krank}`,
      '#F59E0B'
    );
    drawStatTile(
      ctx,
      76 + colW * 2,
      118,
      colW,
      rowH,
      'KORREKTUREN / RÜCKFR.',
      `${kpi.korrekturen.offen} / ${kpi.korrekturen.rueckfrage}`,
      '#F97316'
    );

    drawStatTile(
      ctx,
      34,
      262,
      colW,
      rowH,
      'ÜBERSTUNDEN GESAMT',
      `${kpi.ueberstunden_stunden.toFixed(1)} h`,
      '#A855F7'
    );
    drawStatTile(
      ctx,
      55 + colW,
      262,
      colW,
      rowH,
      'MONATSABSCHLUSS',
      `${kpi.monatsabschluss.stufe}`,
      '#10B981'
    );
    drawStatTile(
      ctx,
      76 + colW * 2,
      262,
      colW,
      rowH,
      'GOBD AUDIT-INTEGRITÄT',
      `${kpi.audit.integritaet_prozent.toFixed(1)} %`,
      '#22C55E'
    );

    const parsedStand = new Date(kpi.stand);
    const standText = Number.isNaN(parsedStand.getTime())
      ? String(kpi.stand)
      : parsedStand.toLocaleString('de-DE');
    ctx.fillStyle = '#94A3B8';
    ctx.font = '18px system-ui, sans-serif';
    ctx.fillText(
      `Stand: ${standText} · Audit-Einträge: ${kpi.audit.eintraege} · Offene Schichten heute: ${kpi.heute.offene_schichten}`,
      36,
      h - 40
    );
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export function renderLeftRadarTexture(
  canvas: HTMLCanvasElement,
  board: BoardResponse | null
): THREE.CanvasTexture {
  const ctx = canvas.getContext('2d')!;
  const w = canvas.width;
  const h = canvas.height;
  drawPanelFrame(ctx, w, h, 'Ressourcen- & Einsatzradar', '7 TAGE SOLL');

  if (!board) {
    ctx.fillStyle = '#94A3B8';
    ctx.font = '24px system-ui, sans-serif';
    ctx.fillText('Lade Planungsdaten …', 40, 180);
  } else {
    const conflicts = board.zeilen.reduce((acc, z) => acc + z.konflikte.length, 0);
    const totalPlanned = board.zeilen.reduce((acc, z) => acc + (z.plan_stunden ?? 0), 0);
    ctx.fillStyle = '#E2E8F0';
    ctx.font = 'bold 24px system-ui, sans-serif';
    ctx.fillText(
      `${board.zeilen.length} Ressourcen · ${board.optionen.maschinen.length} Maschinen · ${board.optionen.auftraege.length} Aufträge`,
      34,
      138
    );
    ctx.fillStyle = conflicts > 0 ? '#FCA5A5' : '#86EFAC';
    ctx.font = 'bold 22px system-ui, sans-serif';
    ctx.fillText(
      `Geplant: ${totalPlanned.toFixed(1)} h · Aktive Konflikte: ${conflicts}`,
      34,
      174
    );

    const preview = board.zeilen.slice(0, 6);
    preview.forEach((z, idx) => {
      const y = 205 + idx * 44;
      const plan = z.plan_stunden ?? 0;
      const soll = z.soll_stunden ?? 40;
      const ratio = soll > 0 ? Math.min(1.2, plan / soll) : 0;

      ctx.fillStyle = '#1E293B';
      ctx.fillRect(34, y, w - 68, 36);
      ctx.fillStyle = ratio > 1 ? '#DC2626' : ratio >= 0.75 ? '#16A34A' : '#0284C7';
      ctx.fillRect(34, y, Math.max(8, Math.min(w - 68, Math.round((w - 68) * (ratio / 1.2)))), 36);

      ctx.fillStyle = '#F8FAFC';
      ctx.font = 'bold 18px system-ui, sans-serif';
      ctx.fillText(z.name, 48, y + 24);
      const label = `${plan.toFixed(1)} / ${soll.toFixed(0)} h`;
      const lw = ctx.measureText(label).width;
      ctx.fillText(label, w - lw - 48, y + 24);
    });
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export function renderPortalTileTexture(
  portal: PortalDefinition,
  hovered: boolean
): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 192;
  const ctx = canvas.getContext('2d')!;

  ctx.fillStyle = hovered ? '#1E293B' : '#0F172A';
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  ctx.fillStyle = portal.accent;
  ctx.fillRect(0, 0, 18, canvas.height);

  ctx.strokeStyle = hovered ? '#FDBA74' : '#475569';
  ctx.lineWidth = hovered ? 8 : 4;
  ctx.strokeRect(4, 4, canvas.width - 8, canvas.height - 8);

  ctx.fillStyle = '#F8FAFC';
  ctx.font = 'bold 34px system-ui, sans-serif';
  ctx.fillText(portal.label, 38, 84);

  ctx.fillStyle = '#CBD5E1';
  ctx.font = '22px system-ui, sans-serif';
  ctx.fillText(portal.sublabel, 38, 128);

  ctx.fillStyle = '#FDBA74';
  ctx.font = 'bold 20px system-ui, sans-serif';
  ctx.fillText(`Öffnen → ${portal.route}`, 38, 166);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}
