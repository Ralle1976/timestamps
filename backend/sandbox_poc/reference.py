"""Pure-Python reference implementations matching ``calc_poc.wasm`` (ADR-001 Pillar 1).

See ``docs/adr/ADR-001-isolation-architecture.md``.
"""
from __future__ import annotations


def ref_netto_minuten(dauer_min: int, pause_min: int) -> int:
    """Pure Python reference matching ``calc_poc.wasm::netto_minuten``."""
    dauer = max(0, dauer_min)
    pause = max(0, pause_min)
    return max(0, dauer - pause)


def ref_arbzg_pflichtpause_min(netto_vor_auto_min: int, ist_minderjaehrig: int) -> int:
    """Pure Python reference matching ``calc_engine/breaks.py::_statutory_required_break_min``."""
    if ist_minderjaehrig != 0:
        if netto_vor_auto_min > 360:
            return 60
        if netto_vor_auto_min > 270:
            return 30
        return 0
    if netto_vor_auto_min > 540:
        return 45
    if netto_vor_auto_min > 360:
        return 30
    return 0


def ref_arbzg_netto_mit_autopause(dauer_min: int, pause_min: int, ist_minderjaehrig: int) -> int:
    """Pure Python reference matching ``calc_engine/breaks.py::_einschleif_auto_deduction``."""
    net_before_auto = ref_netto_minuten(dauer_min, pause_min)
    pause_clamped = max(0, pause_min)
    required = ref_arbzg_pflichtpause_min(net_before_auto, ist_minderjaehrig)
    shortfall = max(0, required - pause_clamped)
    if shortfall <= 0:
        auto = 0
    elif ist_minderjaehrig != 0:
        if net_before_auto > 360:
            auto = min(shortfall, net_before_auto - 360)
        else:
            auto = min(shortfall, max(0, net_before_auto - 270))
    elif net_before_auto <= 540:
        auto = min(shortfall, max(0, net_before_auto - 360))
    elif pause_clamped >= 30:
        auto = min(shortfall, max(0, net_before_auto - 540))
    else:
        over_540 = min(15, max(0, net_before_auto - 540))
        remaining_deficit = max(0, shortfall - over_540)
        under_or_at_540 = net_before_auto - over_540
        deduct_6h_band = min(remaining_deficit, max(0, under_or_at_540 - 360))
        auto = over_540 + deduct_6h_band
    return max(0, net_before_auto - auto)
