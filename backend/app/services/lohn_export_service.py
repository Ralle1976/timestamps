"""
TimeStamps Backend - Lohn-Export-Service (Lauf-Lifecycle)

Orchestriert einen Exportlauf:

  Analytics-Auswertung -> Lohnart-Mapping -> Positionen
  -> Ledger-Plan (neu/korrektur/storno) -> Profil-Datei -> Validierung
  -> Festschreibung (nur beim echten Lauf)

Die Formatseite (Profile, Dateierzeugung, lokale Validierung) liegt in
lohn_export_profile.py.
"""
import calendar
import logging
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload
from app.core.config import settings
from app.models.export_batches import ExportBatch
from app.repositories.export_batch_repo import ExportBatchRepo, item_zu_position
from app.services import dach_csv
from app.services.analytics_service import AnalyticsBericht, AnalyticsService
from app.services.export_ledger import DeltaPlan, naechster_lauf_typ, plane_lauf
from app.services.lohn_export_profile import (
    Kopfdaten,
    ExportProfil,
    FormatUngueltig,
    erzeuge_datei,
    sha256,
    zusatzdatei,
)
from app.services.lohn_positionen import LohnartPosition
from app.services.lohnart_mapping import MappingZeile, datev_standard_mapping, mapping_je_quelle
from app.services.lohnauswertung import (
    fehlende_mappings,
    ist_festgehalt_kennzahl,
    mapping_zeilen_aus_orm,
    positionen_aus_kennzahlen,
)

logger = logging.getLogger(__name__)

MAX_VORSCHAU_ZEILEN = 200


class LohnExportService:
    """Exportlaeufe fuer einen Mandanten (Dry-Run und Festschreibung)."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = ExportBatchRepo(db)
        self.analytics = AnalyticsService(db)

    async def _bericht(
        self,
        *,
        tenant_id: UUID,
        current_user: TokenPayload,
        zeitraum_typ: str,
        stichtag: Optional[date],
        user_id: Optional[UUID],
        kolonne_id: Optional[UUID],
    ) -> AnalyticsBericht:
        return await self.analytics.bericht(
            tenant_id=tenant_id,
            current_user=current_user,
            zeitraum_typ=zeitraum_typ,
            stichtag=stichtag,
            user_id=user_id,
            kolonne_id=kolonne_id,
        )

    async def _mapping(self, tenant_id: UUID, stichtag: date) -> Dict[str, MappingZeile]:
        rows = await self.repo.hole_mandant_mappings(tenant_id)
        mandant = mapping_zeilen_aus_orm(rows) if rows else []
        return mapping_je_quelle(mandant, stichtag, standard=datev_standard_mapping())

    async def _positionen(
        self,
        *,
        tenant_id: UUID,
        bericht: AnalyticsBericht,
        mit_abwesenheiten: bool,
    ) -> Tuple[List[LohnartPosition], List[str]]:
        mapping = await self._mapping(tenant_id, bericht.von)
        positionen = positionen_aus_kennzahlen(
            bericht.kennzahlen,
            von=bericht.von,
            bis=bericht.bis,
            mapping=mapping,
            mit_abwesenheiten=mit_abwesenheiten,
        )
        hinweise = [
            f"Keine Mapping-Regel fuer {quelle} - Lohnart wird nicht exportiert."
            for quelle in fehlende_mappings(mapping, mit_abwesenheiten=mit_abwesenheiten)
        ]

        # Wave 3A: Nachberechnungs-Deltas (MonatsRetroDelta) aus geschlossenen Vormonaten einsteuern
        erlaubte_ids = {k.user_id: k for k in bericht.kennzahlen}
        hole_deltas = getattr(self.repo, "hole_retro_deltas", None)
        deltas = (
            await hole_deltas(
                tenant_id,
                jahr=bericht.von.year,
                monat=bericht.von.month,
                user_ids=list(erlaubte_ids.keys()),
            )
            if erlaubte_ids and callable(hole_deltas)
            else []
        )
        gruppierte_deltas: Dict[Tuple[UUID, str, int, int], Decimal] = {}
        for delta in deltas:
            if delta.user_id not in erlaubte_ids:
                continue
            key = (delta.user_id, delta.lohnart, delta.ursprung_jahr, delta.ursprung_monat)
            gruppierte_deltas[key] = gruppierte_deltas.get(key, Decimal("0.00")) + Decimal(
                str(delta.stunden_delta)
            )

        for (uid, lohnart, u_jahr, u_monat), sum_delta in sorted(
            gruppierte_deltas.items(), key=lambda kv: (str(kv[0][0]), kv[0][2], kv[0][3], kv[0][1])
        ):
            wert = sum_delta.quantize(Decimal("0.01"))
            if wert == 0:
                continue
            kz = erlaubte_ids[uid]
            pnr = getattr(kz, "personalnummer", None) or f"U{kz.user_id.hex[:8].upper()}"
            u_von = date(u_jahr, u_monat, 1)
            u_bis = date(u_jahr, u_monat, calendar.monthrange(u_jahr, u_monat)[1])
            positionen.append(
                LohnartPosition(
                    mitarbeiter_id=kz.user_id,
                    personalnummer=pnr,
                    mitarbeiter_name=getattr(kz, "name", "") or "",
                    lohnart=lohnart,
                    bezeichnung=f"Nachberechnung {u_jahr}-{u_monat:02d}",
                    wert=wert,
                    einheit="STD",
                    kostenstelle=None,
                    zeitraum_von=u_von,
                    zeitraum_bis=u_bis,
                )
            )
        if deltas:
            hinweise.append(
                f"{len(deltas)} Nachberechnungs-Delta(s) aus abgeschlossenen Vormonaten einbezogen."
            )

        festgehalt_namen = [
            getattr(k, "name", "") or str(k.user_id)
            for k in bericht.kennzahlen
            if ist_festgehalt_kennzahl(k)
        ]
        if festgehalt_namen:
            hinweise.append(
                f"Festgehalt-Doppelzahlungs-Schutz aktiv ({len(festgehalt_namen)} Pers.: "
                f"{', '.join(festgehalt_namen[:5])}): keine Regelstunden/Urlaub/Krank exportiert."
            )
        return positionen, hinweise

    async def vorschau(
        self,
        *,
        tenant_id: UUID,
        current_user: TokenPayload,
        profil: ExportProfil,
        zeitraum_typ: str,
        stichtag: Optional[date] = None,
        user_id: Optional[UUID] = None,
        kolonne_id: Optional[UUID] = None,
        modus: str = "DELTA",
        mit_abwesenheiten: bool = False,
        kopf: Optional[Kopfdaten] = None,
        custom_profil: Optional[dach_csv.CsvProfil] = None,
    ) -> Dict[str, Any]:
        """Dry-Run: rechnet den Lauf und prueft das Format, ohne zu buchen."""
        bericht = await self._bericht(
            tenant_id=tenant_id, current_user=current_user, zeitraum_typ=zeitraum_typ,
            stichtag=stichtag, user_id=user_id, kolonne_id=kolonne_id,
        )
        positionen, hinweise = await self._positionen(
            tenant_id=tenant_id, bericht=bericht,
            mit_abwesenheiten=mit_abwesenheiten,
        )
        bestand = await self.repo.hole_bestand(tenant_id, bericht.von, bericht.bis)
        plan = plane_lauf(positionen, bestand, modus=modus)

        format_fehler: List[str] = []
        datei_name = None
        try:
            datei_name, _ = erzeuge_datei(
                profil, plan.positionen, bericht=bericht, kopf=kopf or Kopfdaten(),
                custom_profil=custom_profil,
            )
        except FormatUngueltig as exc:
            format_fehler = exc.fehler

        hinweise.extend(plan.konflikte)
        if bestand and not plan.zu_exportieren and not plan.konflikte:
            hinweise.append(
                "Keine Aenderungen gegenueber der Festschreibung - "
                "ein erneuter Export wuerde doppelt zahlen und wird uebersprungen."
            )
        hinweise.extend(f"Formatpruefung: {fehler}" for fehler in format_fehler)

        return {
            "profil": profil.code,
            "format": profil.format_code,
            "zeitraum": {
                "typ": bericht.zeitraum_typ,
                "label": bericht.zeitraum_label,
                "von": bericht.von.isoformat(),
                "bis": bericht.bis.isoformat(),
            },
            "modus": modus,
            "lauf_typ": naechster_lauf_typ(bestand, plan),
            "leer": plan.leer,
            "datei_name": datei_name,
            "anzahl": _anzahl(plan),
            "summe_wert": str(plan.summe_wert),
            "format_fehler": format_fehler,
            "hinweise": hinweise,
            "positionen": [
                _zeile_dict(zeile) for zeile in plan.zu_exportieren[:MAX_VORSCHAU_ZEILEN]
            ],
            "mitarbeiter": bericht.gesamt_mitarbeiter,
        }

    async def lauf(
        self,
        *,
        tenant_id: UUID,
        current_user: TokenPayload,
        profil: ExportProfil,
        zeitraum_typ: str,
        stichtag: Optional[date] = None,
        user_id: Optional[UUID] = None,
        kolonne_id: Optional[UUID] = None,
        modus: str = "DELTA",
        mit_abwesenheiten: bool = False,
        kopf: Optional[Kopfdaten] = None,
        custom_profil: Optional[dach_csv.CsvProfil] = None,
        notiz: Optional[str] = None,
    ) -> Tuple[Optional[ExportBatch], Dict[str, Any]]:
        """Festschreibung: erzeugt die Datei und bucht das Ledger."""
        bericht = await self._bericht(
            tenant_id=tenant_id, current_user=current_user, zeitraum_typ=zeitraum_typ,
            stichtag=stichtag, user_id=user_id, kolonne_id=kolonne_id,
        )
        positionen, hinweise = await self._positionen(
            tenant_id=tenant_id, bericht=bericht,
            mit_abwesenheiten=mit_abwesenheiten,
        )

        # Sperre vor dem Bestandslesen: sonst koennten zwei parallele
        # Laeufe beide gegen denselben Vorgaenger korrigieren.
        await self.repo.sperre_zeitraum(tenant_id, bericht.von, bericht.bis)
        bestand = await self.repo.hole_bestand(tenant_id, bericht.von, bericht.bis)
        plan = plane_lauf(positionen, bestand, modus=modus)

        if plan.leer:
            return None, {
                "leer": True,
                "anzahl": _anzahl(plan),
                "summe_wert": "0.00",
                "hinweise": hinweise + list(plan.konflikte) or [
                    "Keine Aenderungen - kein Lauf angelegt."
                ],
            }

        datum = datetime.now(timezone.utc).date()
        datei_name, inhalt = erzeuge_datei(
            profil, plan.positionen, bericht=bericht, kopf=kopf or Kopfdaten(),
            erstellt_am=datum, custom_profil=custom_profil,
        )
        neben = zusatzdatei(
            profil, bericht=bericht, kopf=kopf or Kopfdaten(), erstellt_am=datum
        )
        batch = await self.repo.speichere_batch(
            tenant_id=tenant_id,
            batch_nummer=await self.repo.naechste_nummer(tenant_id),
            profil_code=profil.code,
            format_code=profil.format_code,
            zeitraum_von=bericht.von,
            zeitraum_bis=bericht.bis,
            lauf_typ=naechster_lauf_typ(bestand, plan),
            erstellt_von=current_user.user_id,
            datei_name=datei_name,
            datei_pfad=None,
            pruefsumme_sha256=sha256(inhalt),
            basis_batch_id=None,
            plan=plan,
            notiz=notiz,
        )
        batch.datei_pfad = self._speichere_datei(tenant_id, batch.id, datei_name, inhalt)
        if neben is not None:
            # LuG braucht die Steuerdatei neben der Bewegungsdatei; beide
            # liegen im selben mandantengetrennten Lauf-Ordner.
            self._speichere_datei(tenant_id, batch.id, neben[0], neben[1])
        await self.db.flush()

        logger.info(
            "lohn_export festgeschrieben: tenant=%s batch=%s profil=%s zeilen=%s",
            tenant_id, batch.id, profil.code, len(plan.zu_exportieren),
        )
        return batch, {
            "leer": False,
            "batch_id": str(batch.id),
            "batch_nummer": batch.batch_nummer,
            "datei_name": datei_name,
            "pruefsumme_sha256": batch.pruefsumme_sha256,
            "anzahl": _anzahl(plan),
            "summe_wert": str(plan.summe_wert),
            "hinweise": hinweise,
        }

    async def datei(self, tenant_id: UUID, batch_id: UUID) -> Tuple[ExportBatch, bytes]:
        """Ausgelieferte Datei mit Pruefsummen-Kontrolle."""
        batch = await self.repo.hole_batch(tenant_id, batch_id)
        if batch is None:
            raise LookupError("Exportlauf nicht gefunden")
        if not batch.datei_pfad or not Path(batch.datei_pfad).exists():
            raise FileNotFoundError("Exportdatei ist nicht mehr vorhanden")
        inhalt = Path(batch.datei_pfad).read_bytes()
        if batch.pruefsumme_sha256 and sha256(inhalt) != batch.pruefsumme_sha256:
            raise FormatUngueltig(
                ["Datei weicht von der festgeschriebenen Pruefsumme ab - nicht ausliefern."]
            )
        return batch, inhalt

    async def standard_ini(self, tenant_id: UUID, batch_id: UUID) -> Tuple[ExportBatch, bytes]:
        """Steuerdatei eines LuG-Laufs (liegt neben der Bewegungsdatei)."""
        batch = await self.repo.hole_batch(tenant_id, batch_id)
        if batch is None:
            raise LookupError("Exportlauf nicht gefunden")
        if not batch.datei_pfad:
            raise FileNotFoundError("Exportdatei ist nicht mehr vorhanden")
        pfad = Path(batch.datei_pfad).parent / "Standard.ini"
        if batch.profil_code != "DATEV_LUG" or not pfad.exists():
            raise LookupError("Für diesen Lauf gibt es keine Standard.ini")
        return batch, pfad.read_bytes()

    async def items(self, tenant_id: UUID, batch_id: UUID) -> List[LohnartPosition]:
        batch = await self.repo.hole_batch(tenant_id, batch_id)
        if batch is None:
            raise LookupError("Exportlauf nicht gefunden")
        return [item_zu_position(i) for i in await self.repo.hole_items(tenant_id, batch_id)]

    def _speichere_datei(
        self, tenant_id: UUID, batch_id: UUID, name: str, inhalt: bytes
    ) -> str:
        """Mandantengetrennte Ablage (DSGVO Art. 32), Datei nur fuer den Lauf."""
        ziel = Path(settings.EXPORT_DIR) / str(tenant_id) / "batches" / str(batch_id)
        ziel.mkdir(parents=True, exist_ok=True, mode=0o700)
        pfad = ziel / Path(name).name
        pfad.write_bytes(inhalt)
        try:
            pfad.chmod(0o600)
        except OSError:  # Windows kennt keine POSIX-Modi
            pass
        return str(pfad)


def _anzahl(plan: DeltaPlan) -> Dict[str, int]:
    return {
        "neu": len(plan.neue),
        "korrekturen": len(plan.korrekturen),
        "stornos": len(plan.stornos),
        "unveraendert": len(plan.unveraendert),
    }


def _zeile_dict(zeile) -> Dict[str, Any]:
    position = zeile.position
    return {
        "personalnummer": position.personalnummer,
        "name": position.mitarbeiter_name,
        "lohnart": position.lohnart,
        "bezeichnung": position.bezeichnung,
        "wert": str(Decimal(position.wert)),
        "kostenstelle": position.kostenstelle,
        "korrektur_typ": zeile.korrektur_typ,
    }
