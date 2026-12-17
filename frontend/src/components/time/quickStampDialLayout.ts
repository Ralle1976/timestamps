/**
 * Arc geometry of the open QuickStampDial menu. Pure, so the spacing is unit-tested.
 *
 * Points sit on an 82-degree arc around the star button. Up to four points keep a
 * fixed neighbour step: when the menu shrinks or grows (the #94 gate hides stamps
 * the server would reject) only the outermost points disappear or appear and the
 * rest keep their place, so no gap opens. The radius leaves room for the label
 * that hangs below each point.
 */
export type DockSide = 'end' | 'start';

export interface Offset {
  x: number;
  y: number;
}

const ARC_SPAN_DEG = 82;
const ARC_START_DEG: Record<DockSide, number> = { end: -178, start: -84 };
const FIXED_SLOTS = 4;
const RADIUS = 186;
const POINT_SIZE = 46;
const GEAR_SIZE = 44;
const CAPTION_GAP = 12;

/** Customize gear inside the arc; clear of the labels of the first two slots. */
const GEAR: Offset = { x: 70, y: 26 };

export function arcOffsets(count: number, side: DockSide): Offset[] {
  const step = ARC_SPAN_DEG / (Math.max(count, FIXED_SLOTS) - 1);
  return Array.from({ length: count }, (_, i) => {
    const rad = ((ARC_START_DEG[side] + i * step) * Math.PI) / 180;
    return { x: Math.round(Math.cos(rad) * RADIUS), y: Math.round(Math.sin(rad) * RADIUS) };
  });
}

/** Translate for the gear; 'start' mirrors it to the right of the star button. */
export function gearOffset(side: DockSide): Offset {
  return { x: side === 'start' ? GEAR.x : -GEAR.x, y: -GEAR.y };
}

/**
 * Distance in px between the star button's top edge and the bottom edge of a
 * caption above the menu: clear of the gear and of the highest point.
 */
export function captionBottom(points: Offset[], gear: Offset): number {
  const highest = Math.min(gear.y - GEAR_SIZE, ...points.map((p) => p.y - POINT_SIZE));
  return CAPTION_GAP - highest;
}
