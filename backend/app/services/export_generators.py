"""
TimeStamps Backend - Export-Generatoren (Daten, CSV/XML, Dateien, Prüfsummen)

Aus export_service.py extrahiert (Single Responsibility): hier entsteht
der Export-INHALT, der Service orchestriert den Job-Lifecycle.
CSV-Werte werden gegen Formula-Injection gehärtet (Excel/DDE).
"""
import csv
import hashlib
import io
import logging
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.arbeitstag import Arbeitstag
from app.models.export_models import ExportJob
from app.models.mitarbeiter import Mitarbeiter
from app.models.zeiteintrag import Zeiteintrag
from app.services.ist_abgleich_service import (
    berechne_tag,
    lokales_datum,
    paare_pausen,
    paare_schichten,
)
from app.services.milog_service import lade_mindestlohn, milog_warnung
from app.utils.rundung import RundungsTyp

logger = logging.getLogger(__name__)

# OWASP: Zellen mit diesen Präfixen können in Excel Formeln/DDE auslösen
_CSV_GEFAEHRLICHE_PRAEFIXE = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_value(value: str) -> str:
    """Neutralisiert Formula-Injection durch Präfix mit einem Single-Quote."""
    if value.startswith(_CSV_GEFAEHRLICHE_PRAEFIXE):
        return "'" + value
    return value


def csv_zelle(value: Any) -> Any:
    """CSV-Zelle vorbereiten: Strings härten, Zahlen/Typen unverändert lassen.

    Ein negativer Wert wie -5 ist in Excel eine Zahl, keine Formel; ein
    Präfix würde ihn zu Text machen (Summen brechen). Nur Strings können
    Formula-Injection tragen.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return sanitize_csv_value(value)
    if isinstance(value, (int, float, Decimal, bool, date, datetime)):
        return value
    return sanitize_csv_value(str(value))


class ExportGenerators:
    """Erzeugt Exportdaten, Dateien und Prüfsummen für einen Mandanten."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # === Dateiformate ===

    async def generate_csv(self, data: List[Dict[str, Any]], template: str) -> bytes:
        """CSV (Semikolon, UTF-8) mit Formula-Injection-Schutz.

        Hinweis: das template-Argument wird aktuell ignoriert — ein
        definiertes Feldschema je Exporttyp ist ein offener Gap (BP-019).
        """
        if not data:
            return b""

        fields = list(data[0].keys())
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=fields, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        for row in data:
            writer.writerow({k: csv_zelle(v) for k, v in row.items()})
        content = output.getvalue()
        output.close()
        return content.encode("utf-8")

    async def generate_xml(self, data: List[Dict[str, Any]], template: str) -> bytes:
        """Generisches XML (kein Standard-Schema — offener Gap BP-020)."""
        root = ET.Element("Export")
        root.set("template", template)
        root.set("created_at", datetime.now(timezone.utc).isoformat())
        daten_element = ET.SubElement(root, "Daten")

        for i, row in enumerate(data):
            eintrag_element = ET.SubElement(daten_element, "Eintrag")
            eintrag_element.set("id", str(i + 1))
            for key, value in row.items():
                field_element = ET.SubElement(eintrag_element, key)
                field_element.text = str(value) if value is not None else ""

        xml_str = ET.tostring(root, encoding="utf-8", method="xml")
        return b'<?xml version="1.0" encoding="UTF-8"?>\n' + xml_str

    async def calculate_checksum(self, data) -> str:
        """SHA256 über Dateipfad, Bytes oder String."""
        sha256_hash = hashlib.sha256()
        if isinstance(data, str) and Path(data).exists():
            with open(data, "rb") as f:
                for byte_block in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(byte_block)
        elif isinstance(data, bytes):
            sha256_hash.update(data)
        else:
            sha256_hash.update(data.encode("utf-8"))
        return sha256_hash.hexdigest()

    async def save_export_file(self, export_job: ExportJob, content: bytes, extension: str) -> str:
        """Speichert die Exportdatei unter settings.EXPORT_DIR (mandantengetrennt).

        Personendaten dürfen nicht zwischen Benutzern sichtbar sein (DSGVO
        Art. 32) und müssen die GoBD-Aufbewahrungsfrist überleben — kein /tmp.
        """
        export_dir = Path(settings.EXPORT_DIR) / str(export_job.tenant_id)
        export_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        export_dir.chmod(0o700)

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        filename = f"{export_job.export_typ}_{timestamp}{extension}"
        file_path = export_dir / filename
        file_path.write_bytes(content)
        file_path.chmod(0o600)
        return str(file_path)

    # === Daten je Exporttyp ===

    async def _fetch_zeitraum(self, tenant_id: UUID, from_date: datetime, to_date: datetime):
        """Event-Rohdaten + Mitarbeiter des Zeitraums. ±1 Tag Puffer um den
        UTC-Datum-Filter: Events kurz nach lokaler Mitternacht (Europe/Berlin)
        liegen UTC-datiert am Vortag; die Tageszuordnung der Zeilen erfolgt
        anschließend lokal in Python (_tag_rows) mit Zeitraum-Guard.
        Stornierte Einträge sind ausgeblendet (GoBD-Storno statt DELETE)."""
        return (await self.db.execute(
            select(Zeiteintrag, Mitarbeiter)
            .join(Mitarbeiter, Zeiteintrag.user_id == Mitarbeiter.id)
            .where(
                and_(
                    Zeiteintrag.tenant_id == tenant_id,
                    Zeiteintrag.is_storniert.is_(False),
                    func.date(Zeiteintrag.timestamp) >= from_date.date() - timedelta(days=1),
                    func.date(Zeiteintrag.timestamp) <= to_date.date() + timedelta(days=1),
                )
            )
            # Ohne Sortierung nahm 'erster_eintrag_je_tag' das erste Event in
            # DB-Reihenfolge statt des fruehesten des Tages - und genau an
            # diesem Event haengt der MiLoG-Pruefvermerk.
            .order_by(Zeiteintrag.timestamp.asc())
        )).all()

    async def _fetch_arbeitstage(
        self, tenant_id: UUID, from_date: datetime, to_date: datetime
    ) -> Dict[tuple, Arbeitstag]:
        """Tagesaggregate des Ist-Abgleichs, verschlüsselt nach (user_id, tag)."""
        rows = (await self.db.execute(
            select(Arbeitstag).where(
                and_(
                    Arbeitstag.tenant_id == tenant_id,
                    Arbeitstag.tag >= from_date.date(),
                    Arbeitstag.tag <= to_date.date(),
                )
            )
        )).scalars().all()
        return {(a.user_id, a.tag): a for a in rows}

    def _tag_rows(
        self,
        ereignisse: List[tuple],
        arbeitstage: Dict[tuple, Arbeitstag],
        mitarbeiter_map: Dict[UUID, Mitarbeiter],
        von_tag: Optional[date] = None,
        bis_tag: Optional[date] = None,
    ) -> List[Tuple[Dict[str, Any], Optional[Mitarbeiter], Optional[Zeiteintrag]]]:
        """Eine Zeile pro (Mitarbeiter, lokalem Tag) statt pro Stempel-Event.

        Beginn/Ende/Pausen/Gesamt kommen aus dem arbeitstag-Aggregat (D1/D6);
        nur wenn für einen Tag noch kein Aggregat existiert (kein Recalc
        gelaufen), wird es aus den Event-Rohdaten fallback-weise mit derselben
        Paarungslogik berechnet. Rückgabe: (Basiszeile, Mitarbeiter, frühestes
        Event des Tags) — das Event reichert Exporte mit zeiteintrag-
        spezifischen Feldern (reisezeit, homeoffice, ...) an.
        """
        events_je_user: Dict[UUID, List[Zeiteintrag]] = {}
        erster_eintrag_je_tag: Dict[tuple, Zeiteintrag] = {}
        for zeiteintrag, _ in ereignisse:
            events_je_user.setdefault(zeiteintrag.user_id, []).append(zeiteintrag)
            erster_eintrag_je_tag.setdefault(
                (zeiteintrag.user_id, lokales_datum(zeiteintrag.timestamp)), zeiteintrag
            )

        tage = set(arbeitstage.keys()) | set(erster_eintrag_je_tag.keys())
        # Zeitraum-Guard: das um ±1 Tag geweitete Event-Fenster darf keine
        # Tage außerhalb des Export-Zeitraums erzeugen
        if von_tag is not None:
            tage = {t for t in tage if t[1] >= von_tag}
        if bis_tag is not None:
            tage = {t for t in tage if t[1] <= bis_tag}

        zeilen: List[Tuple[Dict[str, Any], Optional[Mitarbeiter], Optional[Zeiteintrag]]] = []
        for user_id, tag in sorted(tage):
            mitarbeiter = mitarbeiter_map.get(user_id)
            aggregate = arbeitstage.get((user_id, tag))
            # Tage ohne Schichtbeginn (frei/Urlaub/Krank/Feiertag ohne Stempel
            # oder nur nach-Mitternacht-Ende einer Vortags-Nachtschicht)
            # haben keine Nachweis-Substanz und werden nicht exportiert.
            if aggregate is not None and aggregate.schicht_start is None:
                continue
            if aggregate is not None:
                beginn = (
                    aggregate.schicht_start.isoformat()
                    if aggregate.schicht_start else None
                )
                ende = (
                    aggregate.schicht_ende.isoformat()
                    if aggregate.schicht_ende else None
                )
                pausen_sek = aggregate.pausen_sek
                gesamt_sek = aggregate.netto_gerundet_sek
            else:
                # Fallback: Tag-Aggregat aus Event-Rohdaten (Paarung wie D1)
                schichten, _ = paare_schichten(events_je_user.get(user_id, []))
                schichten = [
                    (s, e) for s, e in schichten if lokales_datum(s) == tag
                ]
                if not schichten:
                    continue
                werte = berechne_tag(
                    schichten=schichten,
                    pausen=paare_pausen(events_je_user.get(user_id, [])),
                    rundung=RundungsTyp.KEINE,
                )
                beginn = (
                    werte["schicht_start"].isoformat()
                    if werte["schicht_start"] else None
                )
                ende = (
                    werte["schicht_ende"].isoformat()
                    if werte["schicht_ende"] else None
                )
                pausen_sek = werte["pausen_sek"]
                gesamt_sek = werte["netto_gerundet_sek"]

            zeile = {
                "mitarbeiter_id": str(user_id),
                "mitarbeiter_name": mitarbeiter.name if mitarbeiter else None,
                "datum": tag.isoformat(),
                "arbeitsbeginn": beginn,
                "arbeitsende": ende,
                "pausen": str(timedelta(seconds=pausen_sek)),
                "gesamt_arbeitszeit": (
                    str(timedelta(seconds=gesamt_sek)) if gesamt_sek else None
                ),
            }
            zeilen.append(
                (zeile, mitarbeiter, erster_eintrag_je_tag.get((user_id, tag)))
            )
        return zeilen

    async def _tag_zeilen(
        self, tenant_id: UUID, from_date: datetime, to_date: datetime
    ) -> List[Tuple[Dict[str, Any], Optional[Mitarbeiter], Optional[Zeiteintrag]]]:
        """Basiszeilen (eine je Mitarbeiter/Tag) für alle Exporte."""
        ereignisse = await self._fetch_zeitraum(tenant_id, from_date, to_date)
        arbeitstage = await self._fetch_arbeitstage(tenant_id, from_date, to_date)

        user_ids = {zeiteintrag.user_id for zeiteintrag, _ in ereignisse}
        user_ids.update(user_id for user_id, _ in arbeitstage.keys())
        mitarbeiter_map: Dict[UUID, Mitarbeiter] = {}
        if user_ids:
            rows = (await self.db.execute(
                select(Mitarbeiter).where(
                    Mitarbeiter.tenant_id == tenant_id,
                    Mitarbeiter.id.in_(user_ids),
                )
            )).scalars().all()
            mitarbeiter_map = {m.id: m for m in rows}

        return self._tag_rows(
            ereignisse, arbeitstage, mitarbeiter_map,
            von_tag=from_date.date(), bis_tag=to_date.date(),
        )

    async def generate_sv_data(self, tenant_id: UUID, from_date: datetime, to_date: datetime) -> List[Dict[str, Any]]:
        """SV-Prüfung (DRV): Beginn/Ende/Pausen je Tag + Versicherungsnummer."""
        data = []
        for zeile, mitarbeiter, _ in await self._tag_zeilen(tenant_id, from_date, to_date):
            row = dict(zeile)
            row["versicherungsnummer"] = mitarbeiter.sv_nummer if mitarbeiter else None
            data.append(row)
        return data

    async def generate_lohnsteuer_data(self, tenant_id: UUID, from_date: datetime, to_date: datetime) -> List[Dict[str, Any]]:
        """Lohnsteuer-Prüfung (Finanzamt): Steuer-ID + Reise-/Bereitschaftszeit."""
        data = []
        for zeile, mitarbeiter, eintrag in await self._tag_zeilen(tenant_id, from_date, to_date):
            row = dict(zeile)
            row.update({
                "steuer_id": mitarbeiter.steuer_id if mitarbeiter else None,
                "reisezeit": str(eintrag.reisezeit) if eintrag and eintrag.reisezeit else None,
                "bereitschaftszeit": str(eintrag.bereitschaftszeit) if eintrag and eintrag.bereitschaftszeit else None,
                "homeoffice": eintrag.homeoffice if eintrag else None,
                "dienstwagen_nutzung": eintrag.dienstwagen_nutzung if eintrag else None,
            })
            data.append(row)
        return data

    async def generate_fks_zoll_data(self, tenant_id: UUID, from_date: datetime, to_date: datetime) -> List[Dict[str, Any]]:
        """FKS/Zoll (Schwarzarbeit): Ausweisnummer + MiLoG-Nachweis (BP-014/015).

        stundenlohn_eur + mindestlohn_eur + Warnung je Zeile/Mitarbeiter
        (§2 MiLoG); mindestlohn_geprueft ist der manuelle Prüfvermerk auf
        dem Zeiteintrag. SV/Lohnsteuer-Exporte bleiben unberührt."""
        mindestlohn = await lade_mindestlohn(self.db, tenant_id)
        data = []
        for zeile, mitarbeiter, eintrag in await self._tag_zeilen(tenant_id, from_date, to_date):
            row = dict(zeile)
            stundenlohn = mitarbeiter.stundenlohn_eur if mitarbeiter else None
            row.update({
                "ausweisnummer": mitarbeiter.ausweis_nummer if mitarbeiter else None,
                "stundenlohn_eur": str(stundenlohn) if stundenlohn is not None else None,
                "mindestlohn_eur": str(mindestlohn),
                "mindestlohn_geprueft": eintrag.mindestlohn_geprueft if eintrag else None,
                "milog_warnung": milog_warnung(stundenlohn, mindestlohn),
                "kommentar": eintrag.notiz if eintrag else None,
            })
            data.append(row)
        return data
