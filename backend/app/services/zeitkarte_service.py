"""Wochenzeitkarte & Monatszeitkarte (Lohn-Vorbereitungs-Auswertung).

Kombiniert Tagesaggregate (`Arbeitstag`) mit genehmigten/angezeigten
Abwesenheiten (`Antrag`) und Feiertagen zu einer vollstaendigen,
tagesgenauen Wochen- oder Monatszeitkarte pro Mitarbeiter inkl. kompakter
Lohn-Vorbereitungs-Summenkarte:
  - Soll-Stunden, Ist-Stunden, Saldo/Ueberstunden (+ kumuliert), Pausen, Zuschlaege
  - Urlaubstage (U), Krank mit LFZ <= 6 W. (K), Krank ohne LFZ > 6 W. (K0),
    Ueberstundenabbau (ÜA), Sonstige Fehlzeiten (SF)

Strikte RBAC-Durchsetzung wie AnalyticsService:
  - admin: gesamter Mandant (waehlt beliebigen Mitarbeiter)
  - kolonnenfuehrer: eigene Kolonne + selbst
  - mitarbeiter: ausschliesslich eigene Zeitkarte (403 bei fremder user_id)
"""
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional, Tuple
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload
from app.models.antrag import Antrag
from app.models.arbeitstag import Arbeitstag
from app.models.arbeitszeitkalender import Arbeitszeitkalender, WOCHENTAGE as KAL_WOCHENTAGE
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.repositories.arbeitszeitkalender_repo import ArbeitszeitkalenderRepo
from app.services.abwesenheits_klassifikation import klassifiziere_fehlzeit
from app.services.analytics_auswertung import (
    anzeige_name,
    werte_mitarbeiter_aus,
    zeitraum_fuer,
)
from app.services.zeitkarte_layers import lade_zeitkarte_layers
from app.services.analytics_service import AnalyticsService, heute_lokal

BERLIN_TZ = ZoneInfo("Europe/Berlin")
WOCHENTAG_KURZ = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
_TWO = Decimal("0.01")
_STANDARD_TAGES_SOLL = Decimal("8.00")


def _r2(val: Decimal) -> Decimal:
    return val.quantize(_TWO, rounding=ROUND_HALF_UP)


def _fmt_hhmm(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    lokal = dt.astimezone(BERLIN_TZ) if dt.tzinfo else dt
    return lokal.strftime("%H:%M")


async def lade_zeitkarte(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    current_user: TokenPayload,
    zeitraum_typ: str,
    stichtag: Optional[date] = None,
    user_id: Optional[UUID] = None,
) -> dict:
    """Erstellt die Wochen- oder Monatszeitkarte inkl. Lohn-Vorbereitungs-Summenkarte."""
    service = AnalyticsService(db)
    von, bis, label = zeitraum_fuer(zeitraum_typ, stichtag or heute_lokal())

    # Alle im Scope auswaehlbaren Mitarbeiter laden
    alle_erlaubten = await service.lade_mitarbeiter(
        tenant_id=tenant_id,
        current_user=current_user,
    )

    if user_id is not None:
        ziel_liste = await service.lade_mitarbeiter(
            tenant_id=tenant_id,
            current_user=current_user,
            user_id=user_id,
        )
        ziel: Optional[Mitarbeiter] = ziel_liste[0] if ziel_liste else None
    else:
        rolle = (current_user.mitarbeiter.rolle or "") if current_user.mitarbeiter else ""
        if rolle == "admin":
            # Fuer Admin zuerst einen aktiven Mitarbeiter mit eigener Zeiterfassung waehlen
            stempelnde = [m for m in alle_erlaubten if getattr(m, "erfasst_eigene_zeit", True)]
            ziel = stempelnde[0] if stempelnde else (alle_erlaubten[0] if alle_erlaubten else None)
        else:
            ziel = next(
                (m for m in alle_erlaubten if m.id == current_user.user_id),
                alle_erlaubten[0] if alle_erlaubten else None,
            )

    if ziel is None:
        raise LookupError("Kein Mitarbeiter im Auswertungsbereich gefunden")

    # Kolonnenname
    kolonne_name: Optional[str] = None
    if ziel.kolonne_id:
        kolonne_name = (
            await db.execute(
                select(Kolonne.name).where(
                    Kolonne.tenant_id == tenant_id,
                    Kolonne.id == ziel.kolonne_id,
                )
            )
        ).scalar_one_or_none()

    # Kalender / Feiertage / Arbeitstage-Regeln
    cal_repo = ArbeitszeitkalenderRepo(db)
    kalender: Optional[Arbeitszeitkalender] = await cal_repo.get_kalender(tenant_id=tenant_id)
    arbeitstage_weekdays = (
        {KAL_WOCHENTAGE.index(k) for k in kalender.arbeitstage_liste}
        if kalender is not None
        else {0, 1, 2, 3, 4}
    )
    tages_soll_default = (
        _r2(Decimal(str(kalender.wochenstunden)) / Decimal(max(1, len(arbeitstage_weekdays))))
        if kalender is not None and getattr(kalender, "wochenstunden", None)
        else _STANDARD_TAGES_SOLL
    )

    feiertage_rows = await cal_repo.list_feiertage(tenant_id=tenant_id)
    feiertage_map: Dict[date, str] = {
        f.datum: (f.bezeichnung or "Feiertag")
        for f in feiertage_rows
        if von <= f.datum <= bis
    }
    feiertage_set = set(feiertage_map.keys())

    # Arbeitstag-Zeilen + Vortrag
    arbeitstage = await service.lade_zeilen(
        tenant_id=tenant_id, user_ids=[ziel.id], von=von, bis=bis
    )
    arbeitstag_by_date: Dict[date, Arbeitstag] = {z.tag: z for z in arbeitstage}

    vortraege = await service.lade_vortraege(
        tenant_id=tenant_id, user_ids=[ziel.id], von=von
    )
    vortrag_stunden = vortraege.get(ziel.id, Decimal("0.00"))

    auswertung = werte_mitarbeiter_aus(
        zeilen=arbeitstage,
        mitarbeiter=ziel,
        feiertage=feiertage_set,
        vortrag_stunden=vortrag_stunden,
    )
    tages_kennzahlen_map = {t.tag: t for t in auswertung.tage}

    # Aktive Abwesenheiten (genehmigt oder angezeigt) im Zeitraum
    antraege = list(
        (
            await db.execute(
                select(Antrag)
                .where(
                    Antrag.tenant_id == tenant_id,
                    Antrag.user_id == ziel.id,
                    Antrag.status.in_(("genehmigt", "angezeigt")),
                    Antrag.von_datum <= bis,
                    Antrag.bis_datum >= von,
                )
                .order_by(Antrag.von_datum, Antrag.created_at)
            )
        ).scalars().all()
    )

    def _antrag_am_tag(tag: date) -> Optional[Antrag]:
        for a in antraege:
            if a.von_datum <= tag <= a.bis_datum:
                return a
        return None

    # Tageszeilen & Lohn-Vorbereitungs-Summen aufbauen
    tage_out: List[dict] = []

    sum_soll = Decimal("0.00")
    sum_ist = Decimal("0.00")
    sum_pause_min = 0
    sum_nacht = Decimal("0.00")
    sum_sonntag = Decimal("0.00")
    sum_feiertag = Decimal("0.00")

    urlaub_tage = 0
    urlaub_stunden = Decimal("0.00")
    krank_lfz_tage = 0
    krank_lfz_stunden = Decimal("0.00")
    krank_ohne_lfz_tage = 0
    krank_ohne_lfz_stunden = Decimal("0.00")
    uea_tage = 0
    uea_stunden = Decimal("0.00")
    sonstige_tage = 0
    sonstige_stunden = Decimal("0.00")
    arbeitstage_anzahl = 0

    cursor = von
    while cursor <= bis:
        dow = cursor.weekday()
        ist_wochenende = dow not in arbeitstage_weekdays
        feiertag_name = feiertage_map.get(cursor)
        ist_feiertag = feiertag_name is not None

        at = arbeitstag_by_date.get(cursor)
        tk = tages_kennzahlen_map.get(cursor)
        antrag = _antrag_am_tag(cursor)

        kommen = _fmt_hhmm(at.schicht_start) if at else None
        gehen = _fmt_hhmm(at.schicht_ende) if at else None
        pause_min = int(round((at.pausen_sek or 0) / 60)) if at else 0
        nacht = tk.nacht_stunden if tk else Decimal("0.00")
        sonntag = tk.sonntag_stunden if tk else Decimal("0.00")
        feiertag_h = tk.feiertag_stunden if tk else Decimal("0.00")
        hinweise = list(tk.warnungen) if tk else []

        # Soll-Stunden des Tages bestimmen
        if at is not None:
            soll = _r2(Decimal(str(at.soll_stunden or 0)))
        elif not ist_wochenende and not ist_feiertag:
            soll = tages_soll_default
        else:
            soll = Decimal("0.00")

        netto_stempel = (
            _r2(Decimal(int(at.netto_gerundet_sek or 0)) / Decimal(3600))
            if at is not None
            else Decimal("0.00")
        )

        # Prioritaet: 1) gestempelte Arbeit, 2) genehmigte/angezeigte Abwesenheit an Werktag,
        # 3) Arbeitstag-Saldierung (urlaub/krank), 4) Feiertag, 5) Frei
        if netto_stempel > 0:
            ist = netto_stempel
            status_typ = "arbeit"
            status_kuerzel = "A"
            status_label = "Arbeit"
            lohn_wertung = "Arbeitszeit (gestempelt)"
            arbeitstage_anzahl += 1
        elif antrag is not None and not ist_wochenende and not ist_feiertag:
            info = klassifiziere_fehlzeit(antrag.typ)
            status_typ = info.gruppe
            status_kuerzel = info.kuerzel
            status_label = info.label
            lohn_wertung = info.lohn_wertung
            if info.gruppe == "urlaub":
                urlaub_tage += 1
                urlaub_stunden += soll
                ist = soll
            elif info.gruppe == "krank_lfz":
                krank_lfz_tage += 1
                krank_lfz_stunden += soll
                ist = soll
            elif info.gruppe == "krank_ohne_lfz":
                krank_ohne_lfz_tage += 1
                krank_ohne_lfz_stunden += soll
                # Ohne Lohnfortzahlung (Krankengeld): keine AG-Bezahlung, kein Minussaldo
                soll = Decimal("0.00")
                ist = Decimal("0.00")
            elif info.gruppe == "ueberstundenabbau":
                uea_tage += 1
                uea_stunden += soll
                # Ueberstundenabbau: Soll bleibt bestehen, Ist = 0 -> baut Zeitkonto ab!
                ist = Decimal("0.00")
            else:
                sonstige_tage += 1
                sonstige_stunden += soll
                if info.bezahlt:
                    ist = soll
                else:
                    # Unbezahlte Freistellung: weder bezahlt noch Minusstunden
                    soll = Decimal("0.00")
                    ist = Decimal("0.00")
        elif at is not None and at.saldierung_typ in ("urlaub", "krank"):
            info = klassifiziere_fehlzeit(at.saldierung_typ)
            status_typ = info.gruppe
            status_kuerzel = info.kuerzel
            status_label = info.label
            lohn_wertung = info.lohn_wertung
            ist = soll
            if info.gruppe == "urlaub":
                urlaub_tage += 1
                urlaub_stunden += soll
            else:
                krank_lfz_tage += 1
                krank_lfz_stunden += soll
        elif ist_feiertag:
            soll = Decimal("0.00")
            ist = Decimal("0.00")
            status_typ = "feiertag"
            status_kuerzel = "FT"
            status_label = feiertag_name or "Feiertag"
            lohn_wertung = "Gesetzlicher Feiertag"
        else:
            # Zukuenftige Werktage ohne Buchung nicht als Fehlzeit-Minussaldo belasten
            if cursor > heute_lokal():
                soll = Decimal("0.00")
            ist = Decimal("0.00")
            status_typ = "frei"
            status_kuerzel = "—"
            status_label = "Wochenende" if ist_wochenende else "Ohne Buchung"
            lohn_wertung = "—"

        saldo = _r2(ist - soll)

        sum_soll += soll
        sum_ist += ist
        sum_pause_min += pause_min
        sum_nacht += nacht
        sum_sonntag += sonntag
        sum_feiertag += feiertag_h

        tage_out.append({
            "datum": cursor,
            "wochentag": WOCHENTAG_KURZ[dow],
            "ist_wochenende": ist_wochenende,
            "ist_feiertag": ist_feiertag,
            "feiertag_name": feiertag_name,
            "kommen": kommen,
            "gehen": gehen,
            "pause_minuten": pause_min,
            "soll_stunden": float(_r2(soll)),
            "ist_stunden": float(_r2(ist)),
            "saldo_stunden": float(saldo),
            "nacht_stunden": float(_r2(nacht)),
            "sonntag_stunden": float(_r2(sonntag)),
            "feiertag_stunden": float(_r2(feiertag_h)),
            "status_typ": status_typ,
            "status_kuerzel": status_kuerzel,
            "status_label": status_label,
            "lohn_wertung": lohn_wertung,
            "hinweise": hinweise,
        })
        cursor += timedelta(days=1)

    sum_saldo = _r2(sum_ist - sum_soll)
    zuschlaege_gesamt = _r2(sum_nacht + sum_sonntag + sum_feiertag)
    pausen_stunden = _r2(Decimal(sum_pause_min) / Decimal(60))

    layers = await lade_zeitkarte_layers(
        db,
        tenant_id=tenant_id,
        ziel=ziel,
        von=von,
        bis=bis,
        sum_soll=sum_soll,
        sum_ist=sum_ist,
        sum_saldo=sum_saldo,
        vortrag_stunden=vortrag_stunden,
        urlaub_tage=urlaub_tage,
    )
    for row in tage_out:
        tag_d = row["datum"]
        raw_m = layers["raw_metrics_by_day"].get(tag_d, {})
        order_raw_min = layers["order_raw_min_by_day"].get(tag_d, 0)
        diffs: List[str] = []
        if raw_m.get("roh_kommen") and row["kommen"] and raw_m["roh_kommen"] != row["kommen"]:
            diffs.append(f"Kommen {raw_m['roh_kommen']} -> {row['kommen']}")
        if raw_m.get("roh_gehen") and row["gehen"] and raw_m["roh_gehen"] != row["gehen"]:
            diffs.append(f"Gehen {raw_m['roh_gehen']} -> {row['gehen']}")
        if raw_m and int(raw_m.get("roh_pause_minuten", 0)) != int(row["pause_minuten"] or 0):
            diffs.append(f"Pause {raw_m.get('roh_pause_minuten', 0)}m -> {row['pause_minuten']}m")
        if raw_m and abs(float(raw_m.get("roh_stunden", 0.0)) - float(row["ist_stunden"] or 0.0)) >= 0.01:
            diffs.append(f"Ist {float(raw_m.get('roh_stunden', 0.0)):.2f}h -> {float(row['ist_stunden']):.2f}h")

        row["roh_kommen"] = raw_m.get("roh_kommen")
        row["roh_gehen"] = raw_m.get("roh_gehen")
        row["roh_pause_minuten"] = int(raw_m.get("roh_pause_minuten", 0)) if raw_m else 0
        row["roh_stunden"] = float(raw_m.get("roh_stunden", 0.0)) if raw_m else 0.0
        row["roh_hash_prefix"] = raw_m.get("roh_hash_prefix")
        row["auftrag_roh_stunden"] = float(_r2(Decimal(order_raw_min) / Decimal(60)))
        row["auto_pause_konflikt_offen"] = tag_d in layers["offene_autopause_tage"]
        row["notizen_intern"] = layers["notes_intern_by_day"].get(tag_d, [])
        row["notizen_kunde"] = layers["notes_kunde_by_day"].get(tag_d, [])
        row["bewertung_aenderungen"] = diffs
        row["modifiziert"] = bool(diffs)
        row["event_timezones"] = raw_m.get("event_timezones", [])
        row["ortszeit_kommen"] = raw_m.get("ortszeit_kommen")
        row["ortszeit_gehen"] = raw_m.get("ortszeit_gehen")

    return {
        "zeitraum": {
            "typ": zeitraum_typ,
            "label": label,
            "von": von,
            "bis": bis,
        },
        "mitarbeiter": {
            "user_id": ziel.id,
            "name": anzeige_name(ziel),
            "personalnummer": ziel.personalnummer,
            "kolonne_name": kolonne_name,
            "rolle": ziel.rolle,
            "ist_festgehalt": bool(getattr(ziel, "ist_festgehalt", False)),
            "employment_type": str(getattr(ziel, "employment_type", "FULL_TIME") or "FULL_TIME"),
        },
        "auswaehlbare_mitarbeiter": [
            {
                "user_id": m.id,
                "name": anzeige_name(m),
                "personalnummer": m.personalnummer,
            }
            for m in alle_erlaubten
        ],
        "tage": tage_out,
        "konten": layers["konten"],
        "retro_deltas": layers["retro_deltas"],
        "zusammenfassung": {
            "soll_stunden": float(_r2(sum_soll)),
            "ist_stunden": float(_r2(sum_ist)),
            "saldo_stunden": float(sum_saldo),
            "kumulativ_saldo_stunden": float(_r2(vortrag_stunden + sum_saldo)),
            "pausen_minuten": sum_pause_min,
            "pausen_stunden": float(pausen_stunden),
            "zuschlaege_gesamt_stunden": float(zuschlaege_gesamt),
            "nacht_stunden": float(_r2(sum_nacht)),
            "sonntag_stunden": float(_r2(sum_sonntag)),
            "feiertag_stunden": float(_r2(sum_feiertag)),
            "urlaub_tage": urlaub_tage,
            "urlaub_stunden": float(_r2(urlaub_stunden)),
            "krank_mit_lfz_tage": krank_lfz_tage,
            "krank_mit_lfz_stunden": float(_r2(krank_lfz_stunden)),
            "krank_ohne_lfz_tage": krank_ohne_lfz_tage,
            "krank_ohne_lfz_stunden": float(_r2(krank_ohne_lfz_stunden)),
            "ueberstundenabbau_tage": uea_tage,
            "ueberstundenabbau_stunden": float(_r2(uea_stunden)),
            "sonstige_fehlzeit_tage": sonstige_tage,
            "sonstige_fehlzeit_stunden": float(_r2(sonstige_stunden)),
            "arbeitstage_anzahl": arbeitstage_anzahl,
            "compliance_status": auswertung.kennzahlen.compliance_status,
            "lohnbuero_hinweis": (
                "Lohn-Vorbereitungs-Übersicht zur direkten Übergabe an Lohnbüro / Steuerberater "
                "(ersetzt keine Lohnabrechnung)."
            ),
        },
    }
