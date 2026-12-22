#!/usr/bin/env python3
"""
Deterministisches Demo-Seed- & Reset-Skript fuer TimeStamps (DEMO_MODE=true).

Erzeugt den fiktiven Mandanten "Mustermann Bau GmbH" (slug: mustermann-bau)
mit 9 fiktiven Mitarbeitern, 2 Kolonnen, 3 Auftraegen, realistischen
Schichten/Pausen, Arbeitstagen (Analytics/DATEV) und Antraegen.
100 % frei von echten Firmen- oder Personendaten.

Demo-Seed v3 (MS 11) ergaenzt die fachlichen Daten in scripts/demo_seed/:
Qualifikationen, Saetze, Leistungen, Abwesenheitsarten, Urlaubskonten,
Betriebsferien, Korrekturen, Vier-Augen-Freigaben, Exportlauf und
Audit-Chain.

Verwendung:
    python scripts/seed_demo.py          # Idempotentes Seeding
    python scripts/seed_demo.py --reset  # Demo-Mandant neu aufsetzen
    python scripts/seed_demo.py --reset --branche buero_agentur
        # Demo-Mandant mit gewaehltem Branchen-Preset (ohne Angabe: Standard, Auswahl offen)
"""
from __future__ import annotations

import argparse
import asyncio
import os
import secrets
import shutil
import sys
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

_ROOT_DIR = Path(__file__).resolve().parents[1]
for _candidate in (_ROOT_DIR / "backend", _ROOT_DIR):
    if (_candidate / "app").is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from sqlalchemy import delete, select, text  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.database import close_db, get_session_factory, init_db  # noqa: E402
from app.models.antrag import Antrag  # noqa: E402
from app.models.arbeitstag import Arbeitstag  # noqa: E402
from app.models.auftrag import Auftrag  # noqa: E402
from app.models.kolonne import Kolonne  # noqa: E402
from app.models.kolonne_mitglied import KolonneMitglied  # noqa: E402
from app.models.mitarbeiter import Mitarbeiter  # noqa: E402
from app.models.tenant import Tenant, TenantSettings  # noqa: E402
from app.models.zeiteintrag import Zeiteintrag  # noqa: E402
from app.services.branchen_presets import PRESET_IDS, wende_preset_an  # noqa: E402
from demo_seed import seed_demo_fachdaten  # noqa: E402
from demo_seed.reset import vorhandene_reset_tabellen  # noqa: E402
from schichtplan_demo import seed_schichtplan_demo  # noqa: E402

BERLIN_TZ = ZoneInfo("Europe/Berlin")
DEMO_TENANT_SLUG = "mustermann-bau"
DEMO_TENANT_NAME = "Mustermann Bau GmbH"
ABTEILUNG_BY_PNR = {
    "1001": "Verwaltung",
    "1002": "Hochbau",
    "1003": "Hochbau",
    "1004": "Hochbau",
    "1005": "Tiefbau",
    "1006": "Tiefbau",
    "1007": "Bauleitung",
    "1008": "Verwaltung",
    "1009": "Verwaltung",
}


def _recent_workdays(count: int, today: date) -> list[date]:
    days: list[date] = []
    cursor = today - timedelta(days=1)
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    days.reverse()
    return days


async def seed_demo(*, reset: bool = False, branche: str | None = None) -> None:
    if settings.ENVIRONMENT == "production" or not settings.DEMO_MODE:
        raise RuntimeError(
            "Sicherheitsabbruch: seed_demo.py darf nur bei DEMO_MODE=true und ENVIRONMENT!=production laufen."
        )
    demo_pw = os.environ.get("DEMO_SEED_PASSWORD") or secrets.token_urlsafe(24)
    pw_hash = hash_password(demo_pw)

    await init_db()
    try:
        await _seed_demo_session(get_session_factory(), pw_hash=pw_hash, reset=reset, branche=branche)
    finally:
        await close_db()


async def _seed_demo_session(
    session_factory, *, pw_hash: str, reset: bool = False, branche: str | None = None
) -> None:
    async with session_factory() as db:
        existing = (
            await db.execute(select(Tenant).where(Tenant.slug == DEMO_TENANT_SLUG))
        ).scalar_one_or_none()

        if existing is not None:
            if not reset:
                print(f"Demo-Mandant '{DEMO_TENANT_SLUG}' existiert bereits (nutze --reset fuer Neuaufbau).")
                if branche is not None:
                    print("--branche wirkt nur beim Neuaufbau (mit --reset).")
                return
            # Der Reset laeuft stuendlich per Cron. Mehrere Tabellen stoeren beim
            # Mandanten-LOESCHEN:
            #  - zeiteintrag hat den AFTER-DELETE-Trigger audit_zeiteintrag_changes,
            #    der beim Kaskadieren nach mitarbeiter-Loeschung audit_log_user_id_fkey
            #    verletzt (und neue Zeilen gegen audit_log.tenant_id RESTRICT schreibt).
            #  - audit_log, policy_risk_acknowledgements und audit_change_history haben
            #    ON DELETE RESTRICT auf tenants (audit_change_history zusaetzlich einen
            #    Append-Only-Trigger).
            #  - maschinen_zeiteintraege, stundenzettel_pos, schicht_zuordnungen und
            #    schicht_gruppen haben ON DELETE RESTRICT auf Kindtabellen.
            #  - vier_augen_freigaben, beschaeftigungsverbot und gefaehrdungsbeurteilung
            #    haben ON DELETE SET NULL auf mitarbeiter kombiniert mit CHECK-Constraints.
            #  - einsaetze und ressourcen haben CHECK-Constraints auf mitarbeiter_id.
            # Deshalb alle Abhaengigkeiten (insbesondere zeiteintrag VOR audit_log)
            # sauber vor der Mandanten-Loeschung leeren.
            tenant_params = {"tenant_id": existing.id}
            await db.execute(
                text("DELETE FROM vier_augen_freigaben WHERE tenant_id = :tenant_id"),
                tenant_params,
            )
            for dep_table in await vorhandene_reset_tabellen(db):
                await db.execute(
                    text(f"DELETE FROM {dep_table} WHERE tenant_id = :tenant_id"),
                    tenant_params,
                )
            if settings.DEMO_MODE and settings.ENVIRONMENT != "production":
                await db.execute(text("ALTER TABLE zeiteintrag DISABLE TRIGGER USER"))
                try:
                    await db.execute(
                        text("DELETE FROM zeiteintrag WHERE tenant_id = :tenant_id"),
                        tenant_params,
                    )
                finally:
                    await db.execute(text("ALTER TABLE zeiteintrag ENABLE TRIGGER USER"))
            else:
                await db.execute(
                    text("DELETE FROM zeiteintrag WHERE tenant_id = :tenant_id"),
                    tenant_params,
                )
            await db.execute(
                text("DELETE FROM audit_log WHERE tenant_id = :tenant_id"),
                tenant_params,
            )
            await db.execute(
                text("DELETE FROM policy_risk_acknowledgements WHERE tenant_id = :tenant_id"),
                tenant_params,
            )
            if settings.DEMO_MODE and settings.ENVIRONMENT != "production":
                await db.execute(
                    text("ALTER TABLE audit_change_history DISABLE TRIGGER audit_change_history_append_only_trg")
                )
                try:
                    await db.execute(
                        text("DELETE FROM audit_change_history WHERE tenant_id = :tenant_id"),
                        tenant_params,
                    )
                finally:
                    await db.execute(
                        text("ALTER TABLE audit_change_history ENABLE TRIGGER audit_change_history_append_only_trg")
                    )
            await db.execute(delete(Tenant).where(Tenant.id == existing.id))
            await db.flush()
            bauakte_tenant_dir = Path(settings.EXPORT_DIR).resolve().parent / "bauakte" / str(existing.id)
            shutil.rmtree(bauakte_tenant_dir, ignore_errors=True)

        tenant = Tenant(
            name=DEMO_TENANT_NAME,
            slug=DEMO_TENANT_SLUG,
            is_active=True,
            max_users=50,
            subscription_tier="enterprise",
        )
        db.add(tenant)
        await db.flush()

        settings_row = TenantSettings(
            tenant_id=tenant.id,
            mindestlohn_eur=Decimal("13.90"),
            gps_addon_aktiv=True,
            gps_modus="optional",
            gps_default_radius_green_m=100,
            gps_default_radius_yellow_m=300,
            gps_max_accuracy_m=150,
            gps_retention_days=90,
            gps_sichtbar_admin=True,
            gps_sichtbar_zentral_hr=True,
            gps_sichtbar_abteilungsleiter=True,
            gps_sichtbar_mitarbeiter_eigene=True,
        )
        if branche is not None:
            # same source as the router (MS 13): preset chosen, selection closed
            wende_preset_an(settings_row, branche)
            if branche == "bau_handwerk":
                settings_row.aussendienst_pro_aktiv = True
        db.add(settings_row)

        # 2 Kolonnen
        kolonne_nord = Kolonne(
            tenant_id=tenant.id,
            name="Hochbau Team Nord",
            beschreibung="Rohbau- und Mauerwerksarbeiten im Raum Nord",
            is_active=True,
        )
        kolonne_sued = Kolonne(
            tenant_id=tenant.id,
            name="Tiefbau Team Süd",
            beschreibung="Kanal-, Straßen- und Fundamentbau",
            is_active=True,
        )
        db.add_all([kolonne_nord, kolonne_sued])
        await db.flush()

        # 9 fiktive Mitarbeiter. Strikte Rollentrennung (check_admin_readonly_kein_stempel):
        # admin und pruefer_readonly stempeln nicht im Verwaltungs-/Prueferkonto (False).
        employees_spec = [
            # (vorname, nachname, email, rolle, kolonne_id, personalnr, stundenlohn, erfassungsmodus, erfasst_eigene_zeit)
            ("Sabine", "Mustermann", "admin@demo.timestamps.local", "admin", None, "1001", Decimal("28.50"), "kommen_gehen", False),
            ("Markus", "Weber", "kolonnenfuehrer@demo.timestamps.local", "kolonnenführer", kolonne_nord.id, "1002", Decimal("23.40"), "kolonne", True),
            ("Lukas", "Becker", "mitarbeiter@demo.timestamps.local", "mitarbeiter", kolonne_nord.id, "1003", Decimal("18.90"), "kommen_gehen", True),
            ("Anna", "Schmidt", "anna.schmidt@demo.timestamps.local", "mitarbeiter", kolonne_nord.id, "1004", Decimal("19.20"), "auftragsbezogen", True),
            ("Jan", "Hoffmann", "jan.hoffmann@demo.timestamps.local", "kolonnenführer", kolonne_sued.id, "1005", Decimal("22.80"), "multikolonne", True),
            ("Tim", "Klein", "tim.klein@demo.timestamps.local", "mitarbeiter", kolonne_sued.id, "1006", Decimal("16.50"), "auftragsbezogen", True),
            ("Petra", "Schulz", "projektleiter@demo.timestamps.local", "projektleiter", None, "1007", Decimal("31.00"), "auftragsbezogen", True),
            ("Silke", "Bauer", "sachbearbeiter@demo.timestamps.local", "sachbearbeiter_lohn", None, "1008", Decimal("26.30"), "kommen_gehen", True),
            ("Nico", "Redlich", "pruefer@demo.timestamps.local", "pruefer_readonly", None, "1009", None, "kommen_gehen", False),
        ]
        employees: list[Mitarbeiter] = []
        for vorname, nachname, email, rolle, kol_id, pnr, lohn, emodus, flag in employees_spec:
            emp = Mitarbeiter(
                tenant_id=tenant.id,
                kolonne_id=kol_id,
                email=email,
                name=f"{vorname} {nachname}",
                vorname=vorname,
                nachname=nachname,
                personalnummer=pnr,
                abteilung=ABTEILUNG_BY_PNR.get(pnr),
                rolle=rolle,
                stundenlohn_eur=lohn,
                erfasst_eigene_zeit=flag,
                erfassungsmodus=emodus,
                is_active=True,
                password_hash=pw_hash,
            )
            employees.append(emp)
        db.add_all(employees)
        await db.flush()

        kolonne_nord.kolonnenfuehrer_id = employees[1].id
        kolonne_sued.kolonnenfuehrer_id = employees[4].id

        # ORG-014: kolonne_mitglied konsistent zu mitarbeiter.kolonne_id + fuehrer pflegen,
        # damit /teams, Kolonne-/Multikolonne-Buchung und Schichtplan alle Mitglieder sehen.
        kolonne_mitglieder = [
            KolonneMitglied(
                tenant_id=tenant.id,
                kolonne_id=kolonne_nord.id,
                user_id=employees[1].id,
                rolle="fuehrer",
                ist_haupt=True,
            ),
            KolonneMitglied(
                tenant_id=tenant.id,
                kolonne_id=kolonne_nord.id,
                user_id=employees[2].id,
                rolle="mitglied",
                ist_haupt=True,
            ),
            KolonneMitglied(
                tenant_id=tenant.id,
                kolonne_id=kolonne_nord.id,
                user_id=employees[3].id,
                rolle="mitglied",
                ist_haupt=True,
            ),
            KolonneMitglied(
                tenant_id=tenant.id,
                kolonne_id=kolonne_sued.id,
                user_id=employees[4].id,
                rolle="fuehrer",
                ist_haupt=True,
            ),
            KolonneMitglied(
                tenant_id=tenant.id,
                kolonne_id=kolonne_sued.id,
                user_id=employees[5].id,
                rolle="mitglied",
                ist_haupt=True,
            ),
        ]
        db.add_all(kolonne_mitglieder)
        await db.flush()

        # 6 Auftraege (Hochbau, Sanierung, Tiefbau, Ausbau, Montage Wien/AT, Gewerbepark)
        # jeweils mit realistischem Soll-Stunden-Budget fuer Vor-/Nachkalkulation & Leistungsnachweis
        now_berlin = datetime.now(BERLIN_TZ)
        today = now_berlin.date()
        auftraege = [
            Auftrag(
                tenant_id=tenant.id,
                kolonne_id=kolonne_nord.id,
                name="Neubau Kita Sonnenblume",
                nummer="AUF-2026-01",
                kunde="Stadt Musterstadt",
                adresse="Gartenweg 4, 12345 Musterstadt",
                status="aktiv",
                budget_stunden=Decimal("420.00"),
                start_datum=today - timedelta(days=90),
                ende_datum=today + timedelta(days=60),
            ),
            Auftrag(
                tenant_id=tenant.id,
                kolonne_id=kolonne_nord.id,
                name="Sanierung Hauptstraße 12",
                nummer="AUF-2026-02",
                kunde="Wohnbau Beispiel eG",
                adresse="Hauptstraße 12, 12345 Musterstadt",
                status="aktiv",
                budget_stunden=Decimal("280.00"),
                start_datum=today - timedelta(days=45),
                ende_datum=today + timedelta(days=45),
            ),
            Auftrag(
                tenant_id=tenant.id,
                kolonne_id=kolonne_sued.id,
                name="Brückenbau Südabschnitt",
                nummer="AUF-2026-03",
                kunde="Landesbetrieb Straßenbau",
                adresse="Südring km 4, 12345 Musterstadt",
                status="aktiv",
                budget_stunden=Decimal("640.00"),
                start_datum=today - timedelta(days=120),
                ende_datum=today + timedelta(days=90),
            ),
            Auftrag(
                tenant_id=tenant.id,
                kolonne_id=kolonne_nord.id,
                name="Gewerbehalle Nord — Innenausbau",
                nummer="AUF-2026-04",
                kunde="Logistik Nord GmbH",
                adresse="Industriering 18, 12345 Musterstadt",
                status="aktiv",
                budget_stunden=Decimal("195.00"),
                start_datum=today - timedelta(days=20),
                ende_datum=today + timedelta(days=30),
            ),
            Auftrag(
                tenant_id=tenant.id,
                kolonne_id=kolonne_sued.id,
                name="Montage Wien — Bürokomplex Donau",
                nummer="AUF-2026-05",
                kunde="Donau Projektbau AG (AT)",
                adresse="Donau-City-Straße 7, 1220 Wien, Österreich",
                status="aktiv",
                budget_stunden=Decimal("320.00"),
                start_datum=today - timedelta(days=30),
                ende_datum=today + timedelta(days=60),
            ),
            Auftrag(
                tenant_id=tenant.id,
                kolonne_id=kolonne_nord.id,
                name="Rathaus-Vorfeld Pflasterung",
                nummer="AUF-2026-00",
                kunde="Stadt Musterstadt",
                adresse="Rathausplatz 1, 12345 Musterstadt",
                status="abgeschlossen",
                budget_stunden=Decimal("160.00"),
                start_datum=today - timedelta(days=150),
                ende_datum=today - timedelta(days=25),
            ),
        ]
        db.add_all(auftraege)
        await db.flush()

        # Realistische Schichten & Arbeitstage fuer die letzten 10 Werktage
        rest_cutoff = now_berlin - timedelta(hours=15)
        gps_werktag = today - timedelta(days=1)
        while (
            gps_werktag.weekday() >= 5
            or datetime.combine(gps_werktag, time(16, 15), tzinfo=BERLIN_TZ) > rest_cutoff
        ):
            gps_werktag -= timedelta(days=1)

        workdays = _recent_workdays(10, today)
        stempel_eintraege: list[Zeiteintrag] = []
        recent_arbeitstage: list[Arbeitstag] = []
        recent_zeiteintraege: list[Zeiteintrag] = []

        for idx, emp in enumerate(employees):
            if not emp.erfasst_eigene_zeit:
                continue
            auftrag = auftraege[0] if emp.kolonne_id == kolonne_nord.id else auftraege[2]

            for day_idx, tag in enumerate(workdays):
                # Ein Mitarbeiter hat einen Tag etwas laengere Schicht (Pruef-Hinweis, nicht am letzten Werktag)
                end_hour = 17 if (idx == 2 and day_idx == len(workdays) - 2) else 16
                end_minute = 15 if (idx == 2 and tag == gps_werktag) else 0
                start_dt = datetime.combine(tag, time(7, 0), tzinfo=BERLIN_TZ)
                pause_start_dt = datetime.combine(tag, time(12, 0), tzinfo=BERLIN_TZ)
                pause_end_dt = datetime.combine(tag, time(12, 30), tzinfo=BERLIN_TZ)
                end_dt = datetime.combine(tag, time(end_hour, end_minute), tzinfo=BERLIN_TZ)

                # Markus (1), Lukas (2), Anna (3), Jan (4), Tim (5): kein Gehen innerhalb der letzten 15h,
                # damit sofortiges Einstempeln ("Arbeit starten") fuer Einzeln + Kolonne rund um die Uhr gelingt.
                skip_stempel_fuer_ruhezeit = idx in (1, 2, 3, 4, 5) and end_dt > rest_cutoff
                # Auf gps_werktag legt gps_osm_daten.py Lukas' Kommen/Gehen mit GPS-Metadaten an.
                is_lukas_gps_tag = idx == 2 and tag == gps_werktag

                if not skip_stempel_fuer_ruhezeit:
                    if not is_lukas_gps_tag:
                        kommen_eintrag = Zeiteintrag(
                            tenant_id=tenant.id,
                            user_id=emp.id,
                            auftrag_id=auftrag.id,
                            kolonne_id=emp.kolonne_id,
                            typ="kommen",
                            timestamp=start_dt,
                            timestamp_gerundet=start_dt,
                        )
                        stempel_eintraege.append(kommen_eintrag)
                        recent_zeiteintraege.append(kommen_eintrag)

                    recent_zeiteintraege.extend([
                        Zeiteintrag(
                            tenant_id=tenant.id,
                            user_id=emp.id,
                            auftrag_id=auftrag.id,
                            kolonne_id=emp.kolonne_id,
                            typ="pause_start",
                            timestamp=pause_start_dt,
                            timestamp_gerundet=pause_start_dt,
                        ),
                        Zeiteintrag(
                            tenant_id=tenant.id,
                            user_id=emp.id,
                            auftrag_id=auftrag.id,
                            kolonne_id=emp.kolonne_id,
                            typ="pause_ende",
                            timestamp=pause_end_dt,
                            timestamp_gerundet=pause_end_dt,
                        ),
                    ])
                    if not is_lukas_gps_tag:
                        recent_zeiteintraege.append(
                            Zeiteintrag(
                                tenant_id=tenant.id,
                                user_id=emp.id,
                                auftrag_id=auftrag.id,
                                kolonne_id=emp.kolonne_id,
                                typ="gehen",
                                timestamp=end_dt,
                                timestamp_gerundet=end_dt,
                            )
                        )

                brutto_sek = int((end_dt - start_dt).total_seconds())
                pausen_sek = 1800
                netto_sek = brutto_sek - pausen_sek

                recent_arbeitstage.append(
                    Arbeitstag(
                        tenant_id=tenant.id,
                        user_id=emp.id,
                        tag=tag,
                        schicht_start=start_dt,
                        schicht_ende=end_dt,
                        pausen=[{"start": pause_start_dt.isoformat(), "ende": pause_end_dt.isoformat()}],
                        brutto_sek=brutto_sek,
                        pausen_sek=pausen_sek,
                        netto_sek=netto_sek,
                        netto_gerundet_sek=netto_sek,
                        rundung_typ="5_min",
                        soll_stunden=Decimal("8.00"),
                        saldierung_typ="arbeit",
                        quelle="stempel",
                    )
                )

        db.add_all(recent_zeiteintraege)
        db.add_all(recent_arbeitstage)

        # Die Stempel-Zeiteintraege brauchen ihre IDs, bevor die
        # Korrekturantraege darauf verweisen (historische Zeiten per Trigger-Flag erhalten).
        if settings.DEMO_MODE and settings.ENVIRONMENT != "production":
            await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'on'"))
        await db.flush()
        if settings.DEMO_MODE and settings.ENVIRONMENT != "production":
            await db.execute(text("SET LOCAL app.erlaube_historischen_stempel = 'off'"))

        # Antraege: alle 5 Fehlzeit-Typen (U, K, K0, ÜA, SF) + bewusste Team-Kollision
        # im laufenden Monat/2-Wochen-Fenster fuer Zeitachsen-Matrix & Zeitkarte.
        wochen_montag = today - timedelta(days=today.weekday())
        db.add_all([
            # 1) Urlaub (U) — Lukas Becker (Kolonne Nord), genehmigt (Kollision mit Anna!)
            Antrag(
                tenant_id=tenant.id,
                user_id=employees[2].id,
                genehmigt_von=employees[0].id,
                typ="urlaub",
                von_datum=wochen_montag + timedelta(days=2),
                bis_datum=wochen_montag + timedelta(days=4),
                dauer_stunden=Decimal("24.00"),
                grund="Erholungsurlaub",
                status="genehmigt",
            ),
            # 2) Urlaub (U) — Anna Schmidt (Kolonne Nord), genehmigt -> Team-Kollision Mi-Do!
            Antrag(
                tenant_id=tenant.id,
                user_id=employees[3].id,
                genehmigt_von=employees[0].id,
                typ="urlaub",
                von_datum=wochen_montag + timedelta(days=3),
                bis_datum=wochen_montag + timedelta(days=7),
                dauer_stunden=Decimal("32.00"),
                grund="Familienurlaub (Kolonne Nord Kollision)",
                status="genehmigt",
            ),
            # 3) Krank mit LFZ (K) — Tim Klein (Kolonne Sued), angezeigt (§5 EFZG)
            Antrag(
                tenant_id=tenant.id,
                user_id=employees[5].id,
                typ="krank",
                von_datum=wochen_montag + timedelta(days=1),
                bis_datum=wochen_montag + timedelta(days=2),
                dauer_stunden=Decimal("16.00"),
                grund="Arbeitsunfähigkeit mit Lohnfortzahlung (§5 EFZG)",
                status="angezeigt",
            ),
            # 4) Krank ohne LFZ > 6 W. (K0) — Jan Hoffmann (Kolonne Sued), angezeigt (Krankengeld)
            Antrag(
                tenant_id=tenant.id,
                user_id=employees[4].id,
                typ="krank_ohne_lfz",
                von_datum=wochen_montag + timedelta(days=7),
                bis_datum=wochen_montag + timedelta(days=11),
                dauer_stunden=Decimal("40.00"),
                grund="Langzeit-AU > 6 Wochen (Krankengeld §44 SGB V, ohne AG-LFZ)",
                status="angezeigt",
            ),
            # 5) Überstundenabbau (ÜA / fza) — Markus Weber (Kolonne Nord), genehmigt
            Antrag(
                tenant_id=tenant.id,
                user_id=employees[1].id,
                genehmigt_von=employees[0].id,
                typ="fza",
                von_datum=wochen_montag + timedelta(days=8),
                bis_datum=wochen_montag + timedelta(days=9),
                dauer_stunden=Decimal("16.00"),
                grund="Überstundenabbau nach Großbaustelle",
                status="genehmigt",
            ),
            # 6) Sonstige Fehlzeit (SF) — Petra Schulz (unbezahlte Freistellung), genehmigt
            Antrag(
                tenant_id=tenant.id,
                user_id=employees[6].id,
                genehmigt_von=employees[0].id,
                typ="unbezahlt",
                von_datum=wochen_montag + timedelta(days=10),
                bis_datum=wochen_montag + timedelta(days=10),
                dauer_stunden=Decimal("8.00"),
                grund="Unbezahlte Freistellung (Behördengang)",
                status="genehmigt",
            ),
            # 7) Sonstige Fehlzeit bezahlt (SF / sonderurlaub) — Silke Bauer, genehmigt
            Antrag(
                tenant_id=tenant.id,
                user_id=employees[7].id,
                genehmigt_von=employees[0].id,
                typ="sonderurlaub",
                von_datum=wochen_montag + timedelta(days=4),
                bis_datum=wochen_montag + timedelta(days=4),
                dauer_stunden=Decimal("8.00"),
                grund="Sonderurlaub Umzug (§616 BGB, bezahlt)",
                status="genehmigt",
            ),
            # 8) Offener Urlaubsantrag — Lukas Becker (naechster Monat)
            Antrag(
                tenant_id=tenant.id,
                user_id=employees[2].id,
                typ="urlaub",
                von_datum=wochen_montag + timedelta(days=16),
                bis_datum=wochen_montag + timedelta(days=18),
                dauer_stunden=Decimal("24.00"),
                grund="Kurzurlaub (Antrag offen)",
                status="offen",
            ),
        ])

        # Schichtplan-Demodaten (MS 8) in eigenem Modul (File-Size-Governance)
        await seed_schichtplan_demo(
            db,
            tenant=tenant,
            kolonnen=[kolonne_nord, kolonne_sued],
            employees=employees,
            today=today,
        )

        # Fachliche Stammdaten und Prozessdaten (MS 11): Qualifikationen,
        # Saetze, Leistungen, Abwesenheiten, Korrekturen, Vier-Augen,
        # Exportlauf und Audit-Chain.
        fachdaten = await seed_demo_fachdaten(
            db,
            tenant=tenant,
            employees=employees,
            kolonnen=[kolonne_nord, kolonne_sued],
            auftraege=auftraege,
            zeiteintraege=stempel_eintraege,
            today=today,
            recent_days=workdays,
            recent_arbeitstage=recent_arbeitstage,
        )

        await db.commit()
        print(
            f"Demo-Mandant '{DEMO_TENANT_NAME}' ({DEMO_TENANT_SLUG}) erfolgreich "
            f"{'zurückgesetzt und ' if reset else ''}geseedet: 9 Mitarbeiter, 2 Kolonnen, 6 Aufträge."
        )
        print(
            "  Fachdaten: "
            f"{fachdaten['qualifikationen']} Qualifikationen, "
            f"{fachdaten['saetze']} Sätze, "
            f"{fachdaten['leistungen']} Leistungen, "
            f"{fachdaten['abwesenheitsarten']} Abwesenheitsarten, "
            f"{fachdaten['urlaubskonten']} Urlaubskonten, "
            f"{fachdaten['korrekturen']} Korrekturen, "
            f"{fachdaten['vier_augen']} Vier-Augen-Freigaben, "
            f"{fachdaten['exportlauf']} Exportlauf, "
            f"{fachdaten['audit_eintraege']} Audit-Einträge, "
            f"{fachdaten['zeitmodelle']} Zeitmodelle, "
            f"{fachdaten['tarif_slices']} Stichtag-Sätze, "
            f"{fachdaten['auto_pause_konflikte']} Auto-Pause-Konflikte, "
            f"{fachdaten['nachbearbeitungen']} Nachbearbeitungen, "
            f"{fachdaten.get('jahres_arbeitstage', 0)} Jahres-Arbeitstage, "
            f"{fachdaten.get('monatsabschluesse', 0)} Monatsabschlüsse, "
            f"{fachdaten.get('plan_eintraege', 0)} PlanEinträge, "
            f"{fachdaten.get('wave3c_gegenvorschlaege', 0)} Gegenvorschläge, "
            f"{fachdaten.get('wave3c_aussendienst', 0)} Außendienst, "
            f"{fachdaten.get('wave3c_regie', 0)} Regie, "
            f"{fachdaten.get('wave3c_ausland_stempel', 0)} Auslands-Stempel."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="TimeStamps Demo-Daten-Seeder")
    parser.add_argument("--reset", action="store_true", help="Demo-Mandant vor dem Seeding löschen")
    parser.add_argument(
        "--branche",
        choices=PRESET_IDS,
        help="Branchen-Preset des Demo-Mandanten (Standard: bau_handwerk, Branche nicht gewählt)",
    )
    args = parser.parse_args()
    asyncio.run(seed_demo(reset=args.reset, branche=args.branche))


if __name__ == "__main__":
    main()
