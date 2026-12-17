"""Demo-Seed SüdWerk: Bautagebuch, Regieberichte, Bauakte & Außendienst 2025–2026."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Dict, List, Sequence
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.aussendienst import AussendienstBuchung
from app.models.mitarbeiter import Mitarbeiter
from app.models.regiebericht import Regiebericht
from app.models.tenant import Tenant
from app.models.wave3a import AuftragAkteEintrag
from app.models.wave5 import MerkmalDefinition, MerkmalWert
from app.models.zeitbuchung import Zeitbuchung
from app.services.bautagebuch_service import (
    BautagesberichtEingabe,
    GeraeteEinsatz,
    MaterialPosition,
    SubunternehmerAnwesenheit,
    WetterSnapshot,
    erstelle_bautagesbericht,
)

from demo_seed_suedwerk.plan_2y import _det_uuid

_BERLIN_TZ = ZoneInfo("Europe/Berlin")


async def seed_suedwerk_bautagebuch_und_merkmale(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    auftraege: Sequence[Auftrag],
    zeitbuchungen: Sequence[Zeitbuchung],
    today: date,
) -> Dict[str, int]:
    """Erzeugt VOB-Bautagesberichte, Regieberichte, Außendienst-VMA & Merkmale."""
    kunden = [a for a in auftraege if a.typ == "kunde"] or list(auftraege)
    kol_leaders = [e for e in employees if e.rolle == "kolonnenführer"] or [employees[0]]

    # 1. Merkmale (Wave 5: Mitarbeiter- & Auftrags-Tags)
    m_def_fuehrerschein = MerkmalDefinition(
        id=_det_uuid("mdef-fuehrerschein"),
        tenant_id=tenant.id, ziel_typ="mitarbeiter", schluessel="fuehrerschein_ce",
        bezeichnung="Führerschein CE / Kranbefähigung", datentyp="boolean",
        ist_filterrelevant=True, vorne_anzeigen=True, sichtbarkeit="backoffice",
        dsgvo_relevant=False, sortierung=10, is_active=True,
    )
    m_def_projektart = MerkmalDefinition(
        id=_det_uuid("mdef-projektklasse"),
        tenant_id=tenant.id, ziel_typ="auftrag", schluessel="projektklasse",
        bezeichnung="SüdWerk Projektklasse", datentyp="select",
        optionen_json=["Stahlbau", "Anlagenservice 24/7", "PV & Elektro", "Schwerlast"],
        ist_filterrelevant=True, vorne_anzeigen=True, sichtbarkeit="team",
        dsgvo_relevant=False, sortierung=20, is_active=True,
    )
    db.add_all([m_def_fuehrerschein, m_def_projektart])
    await db.flush()

    for idx_m, emp in enumerate(employees[:12]):
        db.add(
            MerkmalWert(
                id=_det_uuid(f"mwert-emp-{emp.id}"),
                tenant_id=tenant.id, definition_id=m_def_fuehrerschein.id,
                entitaet_typ="mitarbeiter", entitaet_id=emp.id, wert_bool=(idx_m % 2 == 0),
            )
        )
    klassen = ("Stahlbau", "Anlagenservice 24/7", "PV & Elektro", "Schwerlast")
    for idx_a, auftr in enumerate(kunden[:6]):
        db.add(
            MerkmalWert(
                id=_det_uuid(f"mwert-auftr-{auftr.id}"),
                tenant_id=tenant.id, definition_id=m_def_projektart.id,
                entitaet_typ="auftrag", entitaet_id=auftr.id, wert_text=klassen[idx_a % len(klassen)],
            )
        )

    # 2. AußendienstBuchung (VMA 8h/24h, km, Übernachtung) auf reale Zeitbuchungen
    aussendienst_count = 0
    for idx_z, zb in enumerate(zeitbuchungen[:36]):
        vma_typ = ("8h", "24h", "kein")[idx_z % 3]
        vma_eur = Decimal("14.00") if vma_typ == "8h" else (Decimal("28.00") if vma_typ == "24h" else Decimal("0.00"))
        ueb = vma_typ == "24h"
        db.add(
            AussendienstBuchung(
                id=_det_uuid(f"aussendienst-{zb.id}"),
                tenant_id=tenant.id,
                zeitbuchung_id=zb.id,
                auftrag_id=zb.auftrag_id,
                fahrtzeit_minuten=45 + (idx_z % 4) * 15,
                fahrtzeit_bezahlt=True,
                kilometer=Decimal(str(64 + (idx_z * 11) % 180)),
                vma_typ=vma_typ,
                vma_eur=vma_eur,
                ausloese_eur=Decimal("18.00") if ueb else Decimal("0.00"),
                material_notiz="HV-Schrauben M20, Dichtringe, Kabeltrassenmaterial",
                uebernachtung=ueb,
                uebernachtung_pauschale_eur=Decimal("85.00") if ueb else None,
                uebernachtung_ort="Duisburg / Essen" if ueb else None,
            )
        )
        aussendienst_count += 1

    # 3. VOB-Bautagesberichte -> Regiebericht + AuftragAkteEintrag (2025 & 2026)
    berichte_defs = (
        (0, date(2025, 3, 18), Decimal("38.5"), "Starkregen ab 13:30 Uhr — Kranarbeiten unterbrochen", True, "Stahlbau Hallenbinder Achse A–D ausgerichtet und verschraubt."),
        (0, date(2025, 8, 22), Decimal("44.0"), None, False, "Richtfest Logistikhalle Nord — Hauptträger komplett montiert."),
        (1, date(2025, 11, 5), Decimal("48.0"), None, False, "24/7 Anlagenservice Turnaround: Hochdruckflansche DN300 geprüft."),
        (2, date(2025, 10, 14), Decimal("36.0"), "Sturmböen >65 km/h auf Modulfeld 3", True, "Wechselrichter-Unterkonstruktion Montagetrupp ELS komplett verankert."),
        (0, date(2026, 2, 18), Decimal("41.5"), None, False, "Fassadenunterkonstruktion Ostseite & Kranverladung."),
        (1, date(2026, 5, 12), Decimal("46.0"), None, False, "Rechenzentrum Kälteleitung Dichtigkeitsprüfung (Druckprobe 18 bar bestanden)."),
        (2, min(date(2026, 9, 22), today - timedelta(days=3)), Decimal("39.0"), None, False, "PV-Carportflotte Strings 1–8 geklemmt & Isolationsmessung protokolliert."),
        (0, max(date(2026, 1, 20), today - timedelta(days=2)), Decimal("34.5"), None, False, "Laufende Montageabnahme und Materialübergabe für Bauleitung."),
    )

    regie_count = 0
    akte_count = 0
    for idx_b, (k_idx, b_day, eig_std, vob_txt, vob_flag, tages_txt) in enumerate(berichte_defs):
        if b_day >= today:
            b_day = today - timedelta(days=idx_b + 2)
        auftr = kunden[k_idx % len(kunden)]
        leader = kol_leaders[idx_b % len(kol_leaders)]
        zb_ref = zeitbuchungen[idx_b] if idx_b < len(zeitbuchungen) else None

        zusammenfassung = erstelle_bautagesbericht(
            BautagesberichtEingabe(
                auftrag_id=str(auftr.id),
                datum=b_day,
                arbeitsstunden_eigenpersonal=eig_std,
                wetter=WetterSnapshot(
                    temperatur_min_c=Decimal("6.0") if b_day.month < 4 else Decimal("14.0"),
                    temperatur_max_c=Decimal("13.0") if b_day.month < 4 else Decimal("23.0"),
                    niederschlag_mm=Decimal("14.5") if vob_flag else Decimal("0.0"),
                    wind_kmh=Decimal("68.0") if vob_flag else Decimal("16.0"),
                    witterung="starkregen" if (vob_flag and "Regen" in (vob_txt or "")) else ("sturm" if vob_flag else "bewoelkt"),
                ),
                geraete=[
                    GeraeteEinsatz(geraet_name="Liebherr LTM 1060 Mobilkran", stunden=Decimal("7.5"), kosten_eur=Decimal("1387.50")),
                    GeraeteEinsatz(geraet_name="MAN TGS Kran-LKW", stunden=Decimal("4.0"), kosten_eur=Decimal("368.00")),
                ],
                subunternehmer=[
                    SubunternehmerAnwesenheit(firma="Gerüstbau Westfalen GmbH", personen=3, stunden=Decimal("8.0"), gewerk="Gerüstbau"),
                ],
                materialien=[
                    MaterialPosition(bezeichnung="HEA 300 Stahlträger feuerverzinkt", menge=Decimal("12.0"), einheit="Stk", lieferschein_nr=f"LS-2026-{idx_b+101}"),
                ],
                tagesleistung_text=tages_txt,
                vob_behinderung=vob_flag,
                vob_grund=vob_txt,
            )
        )

        rb_nr = f"BTB-{b_day.year}-{idx_b + 1:03d}"
        rb = Regiebericht(
            id=_det_uuid(f"regie-{rb_nr}"),
            tenant_id=tenant.id,
            auftrag_id=auftr.id,
            zeitbuchung_id=zb_ref.id if zb_ref else None,
            erstellt_von_user_id=leader.id,
            bericht_nummer=rb_nr,
            titel=f"Bautagesbericht {b_day.strftime('%d.%m.%Y')} — {auftr.nummer}",
            positionen={
                "bautagebuch": zusammenfassung.model_dump(mode="json"),
                "tagesleistung": tages_txt,
            },
            material_notiz="Lieferscheine geprüft und vor Ort verbaut",
            kunden_notiz=vob_txt or "Abnahme Tagesleistung ohne Mängel",
            ist_produktiv=True,
            uebernachtung=(idx_b % 3 == 0),
            kilometer=Decimal("78.5"),
            status="signiert",
            unterzeichner_name=f"{leader.vorname} {leader.nachname} / Bauleitung",
            unterschrift_zeitpunkt=datetime.combine(b_day, time(16, 45), tzinfo=_BERLIN_TZ).astimezone(timezone.utc),
        )
        db.add(rb)
        regie_count += 1

        db.add(
            AuftragAkteEintrag(
                id=_det_uuid(f"akte-btb-{rb_nr}"),
                tenant_id=tenant.id,
                auftrag_id=auftr.id,
                author_user_id=leader.id,
                typ="regiebericht",
                sichtbarkeit="kundenrelevant",
                titel=rb.titel,
                inhalt_text=(
                    f"{tages_txt} | Eigenpersonal: {zusammenfassung.eigenpersonal_stunden} Std, "
                    f"Geräte: {zusammenfassung.geraete_stunden_gesamt} Std ({zusammenfassung.geraete_kosten_eur_gesamt} EUR)"
                    + (f" | VOB-Behinderung: {vob_txt}" if vob_flag else "")
                ),
                zeitbuchung_id=zb_ref.id if zb_ref else None,
                regiebericht_id=rb.id,
                is_storniert=False,
            )
        )
        akte_count += 1

    await db.flush()
    return {
        "bautagesberichte": regie_count,
        "bauakte_eintraege": akte_count,
        "aussendienst_buchungen": aussendienst_count,
    }
