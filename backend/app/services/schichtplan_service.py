"""
TimeStamps Backend - Schichtplan Service (MS 8)

Verbindet die reinen Engines (schichtzyklus_engine, sfn_3b,
schicht_guards) mit dem Data-Layer:

- plan(): Plan-Grid je (Datum, Gruppe) aus Zyklus + Gruppen, gemergt mit
  den auditierten Overrides (schicht_zuordnungen) im Zeitraum.
- zuordnung_speichern(): manuelle Zuordnung/Ausnahme mit Guards
  (ArbZG §5/§6, TzBfG §12). HARD-Befund blockiert, force (Admin)
  ueberspringt den Block — alle Befunde gehen in den Audit-Eintrag.
- tauschen(): Schicht an anderen Mitarbeiter uebertragen (Storno der
  Original-Zuordnung + neue 'tausch'-Zuordnung, GoBD-konform).

Zeitfenster: Schichtzeiten sind Ortszeit Europe/Berlin, Fenster werden
UTC-berechnet (DST-sicher, Muster zeit_auswertung). Unbezahlte
Kurzpausen liegen der Einfachheit halber am Schichtende (fuer Netto
und Nachtkategorie ist nur die Lage am Ende relevant genug; bezahlte
Kurzpausen zaehlen als Arbeitszeit und werden nicht abgezogen).
"""
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Sequence, Tuple
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schichtplan import (
    SchichtDefinition, SchichtZuordnung,
)
from app.repositories.schichtplan_repo import SchichtplanRepo
from app.services.schicht_guards import GuardErgebnis, pruefe_schicht
from app.services.schichtzyklus_engine import (
    SchichtZyklusFehler, baue_zyklus, resolve_plan, validiere_und_vorschau,
)

LOKALE_ZEITZONE = ZoneInfo("Europe/Berlin")
UTC = timezone.utc


class SchichtplanFehler(ValueError):
    """Allgemeiner Fachfehler des Schichtplan-Service."""


class SchichtGuardBlock(SchichtplanFehler):
    """HARD-Befund eines rechtlichen Guards (Router → 422)."""

    def __init__(self, guards: Sequence[GuardErgebnis]):
        self.guards = list(guards)
        meldung = "; ".join(g.text for g in self.guards if g.ebene == "hard")
        super().__init__(meldung or "Guard-Block")


def schichtfenster(
    tag: date, definition: SchichtDefinition
) -> Tuple[datetime, datetime]:
    """UTC-Fenster einer Schicht: Ortszeit tag+start_zeit bis (tag|tag+1)+ende_zeit.

    ende_zeit <= start_zeit bedeutet Uebergang ueber Mitternacht (Nacht).
    """
    start = datetime.combine(tag, definition.start_zeit, tzinfo=LOKALE_ZEITZONE)
    ende_tag = tag if definition.ende_zeit > definition.start_zeit else tag + timedelta(days=1)
    ende = datetime.combine(ende_tag, definition.ende_zeit, tzinfo=LOKALE_ZEITZONE)
    return start.astimezone(UTC), ende.astimezone(UTC)


def pausenfenster(
    tag: date, definition: SchichtDefinition
) -> List[Tuple[datetime, datetime]]:
    """Unbezahlte Kurzpausen als Fenster am Schichtende (Service-Annahme,
    siehe Modul-Docstring)."""
    if definition.kurzpausen_unbezahlt_min <= 0:
        return []
    ende_utc = schichtfenster(tag, definition)[1]
    dauer = timedelta(minutes=definition.kurzpausen_unbezahlt_min)
    return [(ende_utc - dauer, ende_utc)]


class SchichtplanService:
    """Orchestriert Repo + Engines fuer Plan, Zuordnung und Tausch."""

    def __init__(self, session: AsyncSession):
        self.repo = SchichtplanRepo(session)

    # --- Plan ------------------------------------------------------------

    async def plan(
        self, *, tenant_id: UUID, von: date, bis: date
    ) -> Dict:
        """Plan-Grid + Overrides im Zeitraum (fuer PlanResponse)."""
        if von > bis:
            raise SchichtplanFehler("von liegt nach bis")

        definitionen = await self.repo.list_definitionen(tenant_id=tenant_id)
        zyklus_rows = await self.repo.list_zyklen(tenant_id=tenant_id)
        gruppen = await self.repo.list_gruppen(tenant_id=tenant_id)
        overrides = await self.repo.list_zuordnungen(
            tenant_id=tenant_id, von=von, bis=bis
        )

        zyklen = {}
        blocker: List[dict] = []
        for z in zyklus_rows:
            try:
                zyklen[z.id] = baue_zyklus(z.muster, z.zyklus_startdatum)
            except SchichtZyklusFehler as exc:
                blocker.append({
                    "zyklus_id": z.id,
                    "name": z.name,
                    "fehler_code": exc.fehler_code,
                    "hinweis": str(exc),
                })
                continue
            if von < z.zyklus_startdatum:
                blocker.append({
                    "zyklus_id": z.id,
                    "name": z.name,
                    "fehler_code": "ZYKLUS_START_NACH_PLANBEGINN",
                    "hinweis": (
                        f"Zyklus '{z.name}' startet erst am {z.zyklus_startdatum.isoformat()} "
                        f"(Planbeginn: {von.isoformat()})."
                    ),
                })

        # resolve_plan joint Gruppen -> Zyklen ueber die Mapping-Schluessel
        zeilen = resolve_plan(von=von, bis=bis, zyklen=zyklen, gruppen=gruppen)

        tage = [
            {
                "datum": zeile["datum"],
                "zellen": [
                    {
                        "datum": zeile["datum"],
                        "gruppe": zelle["gruppe"],
                        "code": zelle["code"],
                        "quelle": zelle["quelle"],
                    }
                    for zelle in zeile["gruppen"]
                ],
            }
            for zeile in zeilen
        ]
        return {
            "von": von,
            "bis": bis,
            "status": "unvollstaendig" if blocker else "ok",
            "blocker": blocker,
            "definitionen": definitionen,
            "tage": tage,
            "zuordnungen": overrides,
        }

    async def validiere_zyklus_muster(
        self,
        *,
        tenant_id: UUID,
        muster: str,
        zyklus_startdatum: date,
        gruppen_offset: int = 0,
        vorschau_tage: int = 14,
    ) -> Dict:
        """Prueft ein Schichtmuster gegen die aktiven Definitionen des Mandanten."""
        definitionen = await self.repo.list_definitionen(tenant_id=tenant_id)
        defs_je_code = {d.code: d for d in definitionen if getattr(d, "ist_aktiv", True)}
        return validiere_und_vorschau(
            muster=muster,
            zyklus_startdatum=zyklus_startdatum,
            gruppen_offset=gruppen_offset,
            vorschau_tage=vorschau_tage,
            definitionen_je_code=defs_je_code,
        )

    # --- Effektive Schichten eines Users an einem Tag --------------------

    async def user_schichten_am(
        self, *, tenant_id: UUID, user_id: UUID, datum: date
    ) -> List[SchichtDefinition]:
        """Override gewinnt; sonst Zyklus ueber Kolonne->Gruppe des Users."""
        definitionen = {
            d.id: d for d in await self.repo.list_definitionen(tenant_id=tenant_id)
        }

        overrides = await self.repo.list_zuordnungen_fuer_user(
            tenant_id=tenant_id, user_id=user_id, von=datum, bis=datum
        )
        if overrides:
            gefundene = []
            for o in overrides:
                if o.schicht_definition_id in definitionen:
                    gefundene.append(definitionen[o.schicht_definition_id])
            if gefundene:
                return gefundene

        return await self._zyklus_schichten_fuer_user(
            tenant_id=tenant_id, user_id=user_id, datum=datum,
            definitionen=definitionen,
        )

    async def _zyklus_schichten_fuer_user(
        self, *, tenant_id: UUID, user_id: UUID, datum: date,
        definitionen: Dict[UUID, SchichtDefinition],
    ) -> List[SchichtDefinition]:
        """Zyklus-Code des Users an datum (via Hauptkolonne oder Mitgliedschaft)."""
        kolonnen_ids = await self._kolonnen_des_users(tenant_id, user_id)
        if not kolonnen_ids:
            return []
        gruppen = [
            g for g in await self.repo.list_gruppen(tenant_id=tenant_id)
            if g.kolonne_id in kolonnen_ids
        ]
        if not gruppen:
            return []

        schichten: List[SchichtDefinition] = []
        rows = await self.repo.list_zyklen(tenant_id=tenant_id)
        zyklus_je_id = {z.id: z for z in rows}
        for gruppe in gruppen:
            zyklus_row = zyklus_je_id.get(gruppe.zyklus_id)
            if zyklus_row is None:
                continue
            zyklus = baue_zyklus(zyklus_row.muster, zyklus_row.zyklus_startdatum)
            code = zyklus.code_fuer_datum(datum, gruppe.gruppen_offset)
            if code is None:
                continue
            definition = next(
                (d for d in definitionen.values() if d.code == code and d.ist_aktiv),
                None,
            )
            if definition is not None and definition.id not in {
                d.id for d in schichten
            }:
                schichten.append(definition)
        return schichten

    async def _kolonnen_des_users(
        self, tenant_id: UUID, user_id: UUID
    ) -> List[UUID]:
        """Kolonnen-IDs des Users: Hauptkolonne (mitarbeiter.kolonne_id)
        plus Mitgliedschaften (kolonne_mitglied)."""
        from sqlalchemy import select
        from app.models.kolonne_mitglied import KolonneMitglied
        from app.models.mitarbeiter import Mitarbeiter

        stmt = select(Mitarbeiter.kolonne_id).where(
            Mitarbeiter.tenant_id == tenant_id,
            Mitarbeiter.id == user_id,
            Mitarbeiter.kolonne_id.isnot(None),
        )
        result = await self.repo.session.execute(stmt)
        haupt = result.scalar_one_or_none()

        stmt = select(KolonneMitglied.kolonne_id).where(
            KolonneMitglied.tenant_id == tenant_id,
            KolonneMitglied.user_id == user_id,
        )
        result = await self.repo.session.execute(stmt)
        mitglieder = list(result.scalars().all())

        ids: List[UUID] = []
        for k in ([haupt] if haupt else []) + mitglieder:
            if k not in ids:
                ids.append(k)
        return ids

    # --- Zuordnung mit Guards ---------------------------------------------

    async def zuordnung_speichern(
        self, *,
        tenant_id: UUID,
        user_id: UUID,
        datum: date,
        schicht_definition_id: Optional[UUID],
        typ: str = "manuell",
        grund: Optional[str] = None,
        created_by: UUID = None,  # type: ignore[assignment]
        force: bool = False,
        heute: Optional[date] = None,
    ) -> Tuple[SchichtZuordnung, Tuple[GuardErgebnis, ...], Optional[UUID]]:
        """Override-Zuordnung anlegen; Guards laufen gegen Nachbar-Schichten.

        Ersetzt eine identische bestehende (nicht stornierte) Zuordnung per
        Storno (GoBD). Liefert (zuordnung, guards, ersetzte_id) — guards gehen
        in den Audit-Eintrag des Routers, ersetzte_id ist die stornierte
        Vorgaengerin oder None.
        """
        if typ != "ausnahme" and schicht_definition_id is None:
            raise SchichtplanFehler("schicht_definition_id ist bei typ != ausnahme erforderlich")
        definition = None
        if schicht_definition_id is not None:
            definition = await self.repo.get_definition(
                tenant_id=tenant_id, definition_id=schicht_definition_id
            )
            if definition is None:
                raise SchichtplanFehler("Schicht-Definition nicht gefunden")

        heute_eff = heute or date.today()
        guards = await self._guards_fuer(
            tenant_id=tenant_id, user_id=user_id, datum=datum,
            definition=definition, heute=heute_eff,
        )
        hard = [g for g in guards if g.ebene == "hard"]
        if hard and not force:
            raise SchichtGuardBlock(hard)

        # Storno-Replace: identische (nicht stornierte) Zuordnung → Storno
        bestehende = await self.repo.list_zuordnungen_fuer_user(
            tenant_id=tenant_id, user_id=user_id, von=datum, bis=datum
        )
        ersetzte_id = None
        for alt in bestehende:
            if alt.schicht_definition_id == schicht_definition_id:
                ersetzte_id = alt.id
                alt.is_storniert = True
                alt.storniert_am = datetime.now(UTC)
                alt.storniert_von = created_by
                alt.storno_grund = "Ersetzt durch neue Zuordnung (%s)" % typ

        zuordnung = SchichtZuordnung(
            tenant_id=tenant_id,
            user_id=user_id,
            datum=datum,
            schicht_definition_id=schicht_definition_id,
            typ=typ,
            grund=grund,
            created_by=created_by,
        )
        gespeichert = await self.repo.create_zuordnung(zuordnung)
        return gespeichert, guards, ersetzte_id

    async def tauschen(
        self, *,
        tenant_id: UUID,
        zuordnung_id: UUID,
        neuer_user_id: UUID,
        grund: Optional[str] = None,
        actor_id: UUID,
        force: bool = False,
        heute: Optional[date] = None,
    ) -> Tuple[SchichtZuordnung, Tuple[GuardErgebnis, ...]]:
        """Schicht an anderen Mitarbeiter uebertragen.

        GoBD: Original-Zuordnung wird storniert (Storno-Grund = Tausch),
        statt geloescht; neu entsteht eine 'tausch'-Zuordnung mit
        tausch_partner. Guards laufen fuer den UEBERNEHMenden — der
        Abgebende gewinnt Ruhezeit, wenn seine Schicht entfaellt.
        """
        original = await self.repo.get_zuordnung(
            tenant_id=tenant_id, zuordnung_id=zuordnung_id
        )
        if original is None or original.is_storniert:
            raise SchichtplanFehler("Zuordnung nicht gefunden oder storniert")
        if original.user_id == neuer_user_id:
            raise SchichtplanFehler("Tausch mit sich selbst ist unzulaessig")
        if original.schicht_definition_id is None:
            raise SchichtplanFehler("Ausnahme-Zuordnungen (ohne Schicht) sind nicht tauschbar")

        heute_eff = heute or date.today()
        guards = await self._guards_fuer(
            tenant_id=tenant_id, user_id=neuer_user_id, datum=original.datum,
            definition_id=original.schicht_definition_id, heute=heute_eff,
        )
        hard = [g for g in guards if g.ebene == "hard"]
        if hard and not force:
            raise SchichtGuardBlock(hard)

        original.is_storniert = True
        original.storniert_am = datetime.now(UTC)
        original.storniert_von = actor_id
        original.storno_grund = "Tausch an anderen Mitarbeiter"

        zuordnung = SchichtZuordnung(
            tenant_id=tenant_id,
            user_id=neuer_user_id,
            datum=original.datum,
            schicht_definition_id=original.schicht_definition_id,
            typ="tausch",
            grund=grund or original.grund,
            tausch_partner=original.user_id,
            created_by=actor_id,
        )
        gespeichert = await self.repo.create_zuordnung(zuordnung)
        return gespeichert, guards

    # --- Guards -----------------------------------------------------------

    async def _guards_fuer(
        self, *,
        tenant_id: UUID,
        user_id: UUID,
        datum: date,
        definition: Optional[SchichtDefinition] = None,
        definition_id: Optional[UUID] = None,
        heute: date,
    ) -> Tuple[GuardErgebnis, ...]:
        """Guard-Lauf: Schichtfenster + Pausen + Nachbar-Schichten des Users."""
        if definition is None and definition_id is not None:
            definition = await self.repo.get_definition(
                tenant_id=tenant_id, definition_id=definition_id
            )
        if definition is None:
            # Ausnahme-Zuordnung ohne Schicht: nur TzBfG pruefen
            return pruefe_schicht(
                heute=heute, datum=datum,
                schicht=(datetime(datum.year, datum.month, datum.day, 0, tzinfo=UTC),
                         datetime(datum.year, datum.month, datum.day, 0, tzinfo=UTC)),
                pausen=[],
            )

        schicht = schichtfenster(datum, definition)
        pausen = pausenfenster(datum, definition)

        vorherige = await self._nachbar_schicht(
            tenant_id=tenant_id, user_id=user_id,
            von=datum - timedelta(days=1), bis=datum - timedelta(days=1),
            waehle="letzte",
        )
        naechste = await self._nachbar_schicht(
            tenant_id=tenant_id, user_id=user_id,
            von=datum + timedelta(days=1), bis=datum + timedelta(days=1),
            waehle="erste",
        )
        return pruefe_schicht(
            heute=heute, datum=datum, schicht=schicht, pausen=pausen,
            vorherige_schicht=vorherige, naechste_schicht=naechste,
        )

    async def _nachbar_schicht(
        self, *, tenant_id: UUID, user_id: UUID,
        von: date, bis: date, waehle: str,
    ) -> Optional[Tuple[datetime, datetime]]:
        """Frueheste ('erste') bzw. spaeteste ('letzte') Schicht des Users
        im (Ein-Tages-)Zeitraum als UTC-Fenster."""
        definitionen = await self.user_schichten_am(
            tenant_id=tenant_id, user_id=user_id, datum=von
        )
        if not definitionen:
            return None
        fenster = [schichtfenster(von, d) for d in definitionen]
        if waehle == "erste":
            return min(fenster, key=lambda f: f[0])
        return max(fenster, key=lambda f: f[1])
