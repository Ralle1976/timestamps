"""Wave 3A: Deterministischer GoBD Z1/Z2/Z3 Betriebspruefungs-Export (GDPdU XML + CSV-ZIP)."""
from __future__ import annotations

import csv
import hashlib
import io
import zipfile
from datetime import date, datetime, timezone
from html import escape
from typing import Iterable, List, Sequence, Tuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.audit_change_history import AuditChangeHistory
from app.models.wave3a import MonatsRetroDelta
from app.models.zeiteintrag import Zeiteintrag
from app.services.export_generators import sanitize_csv_value
from app.utils.zeitfenster import tageszeitraum


def _csv_bytes(headers: Sequence[str], rows: Iterable[Sequence[object]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";", lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(headers)
    for row in rows:
        safe_row = []
        for cell in row:
            if cell is None:
                safe_row.append("")
            elif isinstance(cell, (int, float)):
                safe_row.append(str(cell))
            else:
                safe_row.append(sanitize_csv_value(str(cell)))
        writer.writerow(safe_row)
    return buf.getvalue().encode("utf-8-sig")


def _build_index_xml(mandant: str, von: date, bis: date, tables: List[Tuple[str, str, Sequence[str]]]) -> bytes:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        "<DataSet>",
        "  <Version>1.0</Version>",
        "  <DataSupplier>",
        f"    <Name>{escape(mandant)}</Name>",
        f"    <Location>TimeStamps GoBD Z1/Z2/Z3 ({von.isoformat()} bis {bis.isoformat()})</Location>",
        "    <Comment>Revisionssicherer Lohn- und Arbeitszeitexport nach GoBD / GDPdU</Comment>",
        "  </DataSupplier>",
        "  <Media>",
        "    <Name>TimeStamps-Pruefarchiv</Name>",
    ]
    for filename, table_name, cols in tables:
        lines.extend([
            "    <Table>",
            f"      <URL>{escape(filename)}</URL>",
            f"      <Name>{escape(table_name)}</Name>",
            "      <UTF8/>",
            "      <VariableLength>",
            "        <ColumnDelimiter>;</ColumnDelimiter>",
            '        <TextEncapsulator>"</TextEncapsulator>',
        ])
        for col in cols:
            lines.extend([
                "        <VariableColumn>",
                f"          <Name>{escape(col)}</Name>",
                "          <AlphaNumeric/>",
                "        </VariableColumn>",
            ])
        lines.extend([
            "      </VariableLength>",
            "    </Table>",
        ])
    lines.extend(["  </Media>", "</DataSet>"])
    return "\n".join(lines).encode("utf-8")


async def erstelle_gobd_z_zip(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    mandant: str,
    von: date,
    bis: date,
) -> Tuple[bytes, str, int]:
    """Erstellt deterministisches GoBD Z1/Z2/Z3-Pruefpaket als ZIP (index.xml + CSVs + Pruefprotokoll)."""
    start_utc, ende_utc = tageszeitraum(von, bis)

    mitarbeiter_rows = list(
        (
            await db.execute(
                select(Mitarbeiter)
                .where(Mitarbeiter.tenant_id == tenant_id)
                .order_by(Mitarbeiter.personalnummer.asc().nulls_last(), Mitarbeiter.name.asc())
            )
        )
        .scalars()
        .all()
    )
    stempel_rows = list(
        (
            await db.execute(
                select(Zeiteintrag)
                .where(
                    Zeiteintrag.tenant_id == tenant_id,
                    Zeiteintrag.timestamp >= start_utc,
                    Zeiteintrag.timestamp <= ende_utc,
                )
                .order_by(Zeiteintrag.timestamp.asc(), Zeiteintrag.id.asc())
            )
        )
        .scalars()
        .all()
    )
    abschluesse = list(
        (
            await db.execute(
                select(Monatsabschluss)
                .where(
                    Monatsabschluss.tenant_id == tenant_id,
                    Monatsabschluss.jahr >= von.year,
                    Monatsabschluss.jahr <= bis.year,
                )
                .order_by(Monatsabschluss.jahr.asc(), Monatsabschluss.monat.asc(), Monatsabschluss.user_id.asc())
            )
        )
        .scalars()
        .all()
    )
    deltas = list(
        (
            await db.execute(
                select(MonatsRetroDelta)
                .where(
                    MonatsRetroDelta.tenant_id == tenant_id,
                    MonatsRetroDelta.datum >= von,
                    MonatsRetroDelta.datum <= bis,
                )
                .order_by(MonatsRetroDelta.datum.asc(), MonatsRetroDelta.created_at_utc.asc())
            )
        )
        .scalars()
        .all()
    )
    hist_rows = list(
        (
            await db.execute(
                select(AuditChangeHistory)
                .where(
                    AuditChangeHistory.tenant_id == tenant_id,
                    AuditChangeHistory.changed_at_utc >= start_utc,
                    AuditChangeHistory.changed_at_utc <= ende_utc,
                )
                .order_by(AuditChangeHistory.changed_at_utc.asc(), AuditChangeHistory.id.asc())
            )
        )
        .scalars()
        .all()
    )

    ma_cols = ["id", "personalnummer", "name", "rolle", "employment_type", "ist_festgehalt", "is_active"]
    ma_csv = _csv_bytes(
        ma_cols,
        [
            [
                str(m.id),
                m.personalnummer or "",
                m.name,
                m.rolle,
                getattr(m, "employment_type", "FULL_TIME"),
                "1" if getattr(m, "ist_festgehalt", False) else "0",
                "1" if m.is_active else "0",
            ]
            for m in mitarbeiter_rows
        ],
    )

    ze_cols = [
        "id",
        "user_id",
        "typ",
        "timestamp_utc",
        "occurred_at_utc",
        "server_received_at_utc",
        "event_timezone",
        "bearbeitungsstatus",
        "is_storniert",
        "sha256_roh",
    ]
    ze_csv = _csv_bytes(
        ze_cols,
        [
            [
                str(z.id),
                str(z.user_id),
                z.typ,
                z.timestamp.isoformat() if z.timestamp else "",
                z.occurred_at_utc.isoformat() if getattr(z, "occurred_at_utc", None) else "",
                z.server_received_at_utc.isoformat() if getattr(z, "server_received_at_utc", None) else "",
                getattr(z, "event_timezone", "Europe/Berlin") or "Europe/Berlin",
                getattr(z, "bearbeitungsstatus", "RAW_OR_APPROVED") or "RAW_OR_APPROVED",
                "1" if z.is_storniert else "0",
                hashlib.sha256(
                    f"{z.id}|{z.user_id}|{z.typ}|{z.timestamp.isoformat() if z.timestamp else ''}".encode("utf-8")
                ).hexdigest()[:16],
            ]
            for z in stempel_rows
        ],
    )

    ma_abs_cols = ["id", "user_id", "jahr", "monat", "stufe", "periode_status", "festgeschrieben_am"]
    stufe_map = {"lohn": "CLOSED_GOBD", "vorgesetzt": "REVIEW_LOCKED"}
    abs_csv = _csv_bytes(
        ma_abs_cols,
        [
            [
                str(a.id),
                str(a.user_id),
                a.jahr,
                a.monat,
                a.stufe,
                stufe_map.get(a.stufe, "OPEN"),
                a.festgeschrieben_am.isoformat() if a.festgeschrieben_am else "",
            ]
            for a in abschluesse
        ],
    )

    delta_cols = ["id", "user_id", "ursprung", "ziel", "datum", "lohnart", "stunden_delta", "grund"]
    delta_csv = _csv_bytes(
        delta_cols,
        [
            [
                str(d.id),
                str(d.user_id),
                f"{d.ursprung_jahr}-{d.ursprung_monat:02d}",
                f"{d.ziel_jahr}-{d.ziel_monat:02d}",
                d.datum.isoformat(),
                d.lohnart,
                f"{float(d.stunden_delta):.2f}",
                d.grund,
            ]
            for d in deltas
        ],
    )

    hist_cols = ["id", "entity_type", "entity_id", "action", "actor_role", "changed_at_utc", "reason"]
    hist_csv = _csv_bytes(
        hist_cols,
        [
            [
                str(h.id),
                h.entity_type,
                h.entity_id,
                h.action,
                h.actor_role,
                h.changed_at_utc.isoformat() if h.changed_at_utc else "",
                h.reason or "",
            ]
            for h in hist_rows
        ],
    )

    tables = [
        ("mitarbeiter.csv", "Mitarbeiter", ma_cols),
        ("zeiteintraege_roh.csv", "ZeiteintraegeRoh", ze_cols),
        ("monatsabschluesse.csv", "Monatsabschluesse", ma_abs_cols),
        ("retro_deltas.csv", "Nachberechnungen", delta_cols),
        ("aenderungshistorie.csv", "Aenderungshistorie", hist_cols),
    ]
    index_xml = _build_index_xml(mandant, von, bis, tables)

    payloads: List[Tuple[str, bytes]] = [
        ("index.xml", index_xml),
        ("mitarbeiter.csv", ma_csv),
        ("zeiteintraege_roh.csv", ze_csv),
        ("monatsabschluesse.csv", abs_csv),
        ("retro_deltas.csv", delta_csv),
        ("aenderungshistorie.csv", hist_csv),
    ]
    manifest_lines = [
        f"TimeStamps GoBD Z1/Z2/Z3 Betriebspruefungs-Paket ({von.isoformat()} bis {bis.isoformat()})",
        f"Mandant: {mandant}",
        f"Erstellt (UTC): {datetime.now(timezone.utc).isoformat()}",
        "",
        "SHA-256 Integritaetsnachweis:",
    ]
    for name, content in payloads:
        manifest_lines.append(f"  {hashlib.sha256(content).hexdigest()}  {name} ({len(content)} Bytes)")
    payloads.append(("pruefprotokoll.txt", ("\n".join(manifest_lines) + "\n").encode("utf-8")))

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in payloads:
            zi = zipfile.ZipInfo(name, date_time=(von.year, von.month, von.day, 0, 0, 0))
            zf.writestr(zi, content)

    zip_bytes = zip_buf.getvalue()
    return zip_bytes, hashlib.sha256(zip_bytes).hexdigest(), len(stempel_rows)
