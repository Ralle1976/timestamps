"""Wave 3A Tests: Zwei-Ebenen-Notizen, Zeitkarte PDF, R8/Retro/Festgehalt, GoBD Z1-Z3 & Bauakte."""
from __future__ import annotations

import base64
import io
import zipfile
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from PIL import Image

from app.core.auth import TokenPayload
from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.wave3a import AuftragDokument
from app.services import monatsabschluss_service as mas
from app.services.bauakte_service import (
    lade_dokument_bytes,
    pruefe_auftragszugriff,
    sniff_magic,
    strip_exif_image,
)
from app.services.datev_export import datev_lohnarten_csv
from app.services.gobd_z_export import erstelle_gobd_z_zip
from app.services.lohnauswertung import lohnart_wert
from app.services.regiebericht_pdf import regiebericht_pdf
from app.services.zeitkarte_pdf import zeitkarte_pdf


class FakeScalarResult:
    def __init__(self, items):
        self._items = list(items)

    def scalars(self):
        return self

    def all(self):
        return list(self._items)

    def first(self):
        return self._items[0] if self._items else None

    def scalar_one_or_none(self):
        return self._items[0] if self._items else None

    def scalar(self):
        return self._items[0] if self._items else None


class FakeQueueDb:
    def __init__(self, responses):
        self._queue = list(responses)
        self.added = []
        self.flush = AsyncMock()

    def add(self, obj):
        self.added.append(obj)

    async def execute(self, _stmt):
        assert self._queue, "Unerwarteter SQL-Aufruf"
        return self._queue.pop(0)


def test_festgehalt_doppelzahlungsschutz_in_lohnauswertung_und_datev():
    uid = uuid4()
    fest_ma = SimpleNamespace(
        user_id=uid,
        name="Silke Bauer",
        personalnummer="1008",
        kolonne_id=None,
        soll_stunden=Decimal("160.00"),
        ist_stunden=Decimal("170.00"),
        saldo_stunden=Decimal("10.00"),
        kumulativ_saldo_stunden=Decimal("10.00"),
        urlaub_stunden=Decimal("8.00"),
        krank_stunden=Decimal("8.00"),
        nacht_stunden=Decimal("4.00"),
        sonntag_stunden=Decimal("0.00"),
        feiertag_stunden=Decimal("0.00"),
        ist_festgehalt=True,
    )
    assert lohnart_wert(fest_ma, "normalstunden") == Decimal("0.00")
    assert lohnart_wert(fest_ma, "urlaub") == Decimal("0.00")
    assert lohnart_wert(fest_ma, "krank") == Decimal("0.00")
    assert lohnart_wert(fest_ma, "ueberstunden") == Decimal("10.00")
    assert lohnart_wert(fest_ma, "nachtstunden") == Decimal("4.00")

    csv_bytes = datev_lohnarten_csv([fest_ma], "2026-12").decode("utf-8-sig")
    assert ";1000;" not in csv_bytes
    assert ";1001;Ueberstunden;10,00;" in csv_bytes
    assert ";1010;Nachtstunden;4,00;" in csv_bytes


def test_regiebericht_pdf_rendert_nur_kunden_notiz_nie_material_oder_intern():
    rb = SimpleNamespace(
        bericht_nummer=42,
        titel="Abnahme Rohbau Kita",
        positionen=[
            {
                "beschreibung": "Stahltraeger montiert",
                "menge": "4.0",
                "einheit": "h",
                "einzelpreis": "65.00",
            }
        ],
        kunden_notiz="Abnahme Bauabschnitt Nord mit Bauleitung",
        material_notiz="INTERN EK 120 EUR Marge",
        unterzeichner_name=None,
        unterschrift_zeitpunkt=None,
        unterschrift_hash=None,
        unterschrift_png=None,
    )
    pdf_bytes = regiebericht_pdf(
        bericht=rb,
        mandant="Mustermann Bau GmbH",
        auftrag_name="Neubau Kita",
        erstellt_am=datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc),
    )
    assert pdf_bytes.startswith(b"%PDF-")
    assert b"Abnahme Bauabschnitt Nord" in pdf_bytes
    assert b"INTERN EK 120 EUR" not in pdf_bytes


def test_zeitkarte_pdf_rendert_bewertet_und_rohstempel_mit_unterschriften():
    daten = {
        "mitarbeiter": {"name": "Lukas Becker", "personalnummer": "1003"},
        "zeitraum": {"label": "Dezember 2026", "von": "2026-12-01", "bis": "2026-12-31"},
        "konten": [
            {"label": "Soll / Ist", "wert": "160.00 / 152.00 h"},
            {"label": "Resturlaub 2026", "wert": "12.0 Tage"},
        ],
        "retro_deltas": [
            {"ursprung_periode": "2026-11", "stunden_delta": 2.0, "grund": "Nachtrag Bau"}
        ],
        "zusammenfassung": {"soll_stunden": 152.0, "ist_stunden": 160.0, "saldo_stunden": 8.0},
        "tage": [
            {
                "datum": "2026-12-10",
                "wochentag": "Do",
                "status_kuerzel": "A",
                "status_label": "Arbeit",
                "kommen": "07:00",
                "gehen": "16:00",
                "pause_minuten": 30,
                "roh_kommen": "06:58",
                "roh_gehen": "16:02",
                "roh_pause_minuten": 30,
                "roh_stunden": 8.57,
                "roh_hash_prefix": "ab12cd34",
                "soll_stunden": 8.5,
                "ist_stunden": 8.5,
                "saldo_stunden": 0.0,
                "auftrag_roh_stunden": 8.57,
                "auto_pause_konflikt_offen": True,
                "lohn_wertung": "Regulaere Arbeitszeit",
                "bewertung_aenderungen": ["Kommen 06:58 -> 07:00"],
            }
        ],
    }
    pdf_bew = zeitkarte_pdf(
        daten,
        mandant="Mustermann Bau GmbH",
        modus="bewertet",
        erstellt_am=datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc),
    )
    pdf_roh = zeitkarte_pdf(
        daten,
        mandant="Mustermann Bau GmbH",
        modus="rohstempel",
        erstellt_am=datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc),
    )
    assert pdf_bew.startswith(b"%PDF-")
    assert pdf_roh.startswith(b"%PDF-")
    assert b"BEWERTET" in pdf_bew
    assert b"ROHSTEMPEL" in pdf_roh
    assert b"Roh-Hash ab12cd34" in pdf_roh
    assert b"Unterschrift Mitarbeiter" in pdf_bew


@pytest.mark.asyncio
async def test_gobd_z1_z2_z3_zip_enthaelt_xml_csvs_und_pruefprotokoll():
    tid = uuid4()
    uid = uuid4()
    ma = SimpleNamespace(
        id=uid,
        personalnummer="1008",
        name="=Silke Bauer",
        rolle="sachbearbeiter_lohn",
        employment_type="FULL_TIME",
        ist_festgehalt=True,
        is_active=True,
    )
    ze = SimpleNamespace(
        id=uuid4(),
        user_id=uid,
        typ="kommen",
        timestamp=datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc),
        occurred_at_utc=datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc),
        server_received_at_utc=datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc),
        event_timezone="Europe/Berlin",
        bearbeitungsstatus="RAW_OR_APPROVED",
        is_storniert=False,
    )
    db = FakeQueueDb(
        [
            FakeScalarResult([ma]),
            FakeScalarResult([ze]),
            FakeScalarResult([]),
            FakeScalarResult([]),
            FakeScalarResult([]),
        ]
    )
    zip_bytes, sha_hex, count = await erstelle_gobd_z_zip(
        db,
        tenant_id=tid,
        mandant="Mustermann & Co <GmbH>",
        von=date(2026, 12, 1),
        bis=date(2026, 12, 31),
    )
    assert count == 1
    assert len(sha_hex) == 64
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = set(zf.namelist())
        assert {
            "index.xml",
            "mitarbeiter.csv",
            "zeiteintraege_roh.csv",
            "monatsabschluesse.csv",
            "retro_deltas.csv",
            "aenderungshistorie.csv",
            "pruefprotokoll.txt",
        } <= names
        xml_txt = zf.read("index.xml").decode("utf-8")
        assert "Mustermann &amp; Co &lt;GmbH&gt;" in xml_txt
        ma_txt = zf.read("mitarbeiter.csv").decode("utf-8-sig")
        assert "'=Silke Bauer" in ma_txt  # Formula-Injection-Schutz


@pytest.mark.asyncio
async def test_r8_blocker_und_period_status_map():
    assert mas.period_status_map("keine") == "OPEN"
    assert mas.period_status_map("mitarbeiter") == "OPEN"
    assert mas.period_status_map("vorgesetzt") == "REVIEW_LOCKED"
    assert mas.period_status_map("lohn") == "CLOSED_GOBD"

    tid, uid = uuid4(), uuid4()
    low_wage_ma = SimpleNamespace(id=uid, ist_festgehalt=False, stundenlohn_eur=Decimal("12.80"))
    db = FakeQueueDb(
        [
            FakeScalarResult([]),  # zeiteintraege
            FakeScalarResult([]),  # kalender None -> skip 2
            FakeScalarResult([]),  # offene antraege
            FakeScalarResult([]),  # offene korrektur
            FakeScalarResult([0]),  # arbzg warnungen
            FakeScalarResult([]),  # row_holen -> None
            FakeScalarResult([date(2026, 12, 9)]),  # auto_pause_ungeklaert
            FakeScalarResult([date(2026, 12, 8)]),  # PENDING_APPROVAL NachbearbeitungAntrag
            FakeScalarResult([low_wage_ma]),  # MiLoG < 13.90
        ]
    )
    res = await mas.blocker_checkliste(db, tid, uid, 2026, 12, include_r8_wave3a=True)
    codes = {b["code"] for b in res["blocker"]}
    assert not res["ok"]
    assert codes == {"auto_pause_ungeklaert", "offene_nachbearbeitung", "milog_unterschritten"}


def test_bauakte_magic_bytes_blockt_svg_html_und_exif_strip():
    with pytest.raises(HTTPException) as svg_exc:
        sniff_magic(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>')
    assert svg_exc.value.status_code == 415

    with pytest.raises(HTTPException) as html_exc:
        sniff_magic(b"<!DOCTYPE html><html><body>XSS</body></html>")
    assert html_exc.value.status_code == 415

    img = Image.new("RGB", (40, 30), (200, 120, 60))
    buf = io.BytesIO()
    exif = Image.Exif()
    exif[0x010F] = "SecretCameraVendor"
    img.save(buf, format="JPEG", exif=exif)
    raw_jpg = buf.getvalue()
    mime, ext, typ = sniff_magic(raw_jpg)
    assert (mime, ext, typ) == ("image/jpeg", ".jpg", "foto")
    cleaned = strip_exif_image(raw_jpg, mime)
    with Image.open(io.BytesIO(cleaned)) as out_img:
        assert not out_img.getexif()


@pytest.mark.asyncio
async def test_bauakte_isolation_und_dsgvo_raw_403(tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.EXPORT_DIR", str(tmp_path / "exports"))
    tid, auftrag_id, user_id = uuid4(), uuid4(), uuid4()

    # 1. sachbearbeiter_lohn wird immer mit 403 gesperrt
    lohn_user = TokenPayload({"sub": str(uuid4()), "exp": 9999999999})
    lohn_user.user_id = user_id
    lohn_user.mitarbeiter = SimpleNamespace(
        id=user_id, rolle="sachbearbeiter_lohn", is_active=True, kolonne_id=None
    )
    with pytest.raises(HTTPException) as lohn_exc:
        await pruefe_auftragszugriff(
            FakeQueueDb([]), tenant_id=tid, auftrag_id=auftrag_id, current_user=lohn_user
        )
    assert lohn_exc.value.status_code == 403

    # 2. DSGVO-geschwaerztes Foto: /raw -> 403 fuer Feldrolle, aber erlaubt fuer Admin
    from app.services.bauakte_service import bauakte_root

    raw_rel = f"{tid}/{auftrag_id}/test_raw.png"
    prev_rel = f"{tid}/{auftrag_id}/test_prev.png"
    (bauakte_root() / raw_rel).parent.mkdir(parents=True, exist_ok=True)
    img_buf = io.BytesIO()
    Image.new("RGB", (10, 10), (255, 0, 0)).save(img_buf, format="PNG")
    (bauakte_root() / raw_rel).write_bytes(img_buf.getvalue())
    prev_buf = io.BytesIO()
    Image.new("RGB", (10, 10), (0, 0, 0)).save(prev_buf, format="PNG")
    (bauakte_root() / prev_rel).write_bytes(prev_buf.getvalue())

    dok = AuftragDokument(
        id=uuid4(),
        tenant_id=tid,
        auftrag_id=auftrag_id,
        datei_typ="foto",
        datei_name="baustelle.png",
        mime_type="image/png",
        groesse_bytes=100,
        raw_storage_key=raw_rel,
        raw_sha256="a" * 64,
        preview_storage_key=prev_rel,
        preview_sha256="b" * 64,
        enthaelt_schwaerzung=True,
    )
    with pytest.raises(HTTPException) as raw_exc:
        lade_dokument_bytes(dok, variant="raw", actor_role="mitarbeiter")
    assert raw_exc.value.status_code == 403

    prev_bytes, mime, _ = lade_dokument_bytes(dok, variant="file", actor_role="mitarbeiter")
    assert prev_bytes == prev_buf.getvalue()
    assert mime == "image/png"

    admin_raw, _, _ = lade_dokument_bytes(dok, variant="raw", actor_role="admin")
    assert admin_raw == img_buf.getvalue()


@pytest.mark.asyncio
async def test_zeitbuchung_repo_hat_gobd_notiz_sperre():
    from app.repositories.zeitbuchung_repo import ZeitbuchungRepo

    tid, uid, bid = uuid4(), uuid4(), uuid4()
    buchung = SimpleNamespace(
        id=bid,
        user_id=uid,
        start_zeit=datetime(2026, 12, 10, 7, 0, tzinfo=timezone.utc),
    )

    # 1. Signierter Regiebericht sperrt direkt
    db_regie = FakeQueueDb([FakeScalarResult([uuid4()])])
    assert "Signierter Regiebericht" in (
        await ZeitbuchungRepo(db_regie).hat_gobd_notiz_sperre(tenant_id=tid, buchung=buchung) or ""
    )

    # 2. GoBD-Monat (lohn) sperrt direkt
    db_monat = FakeQueueDb([FakeScalarResult([]), FakeScalarResult([uuid4()])])
    assert "GoBD-Monat" in (
        await ZeitbuchungRepo(db_monat).hat_gobd_notiz_sperre(tenant_id=tid, buchung=buchung) or ""
    )

    # 3. Freigegebener Stundenzettel (ISO-KW) sperrt direkt
    db_sz = FakeQueueDb([FakeScalarResult([]), FakeScalarResult([]), FakeScalarResult([uuid4()])])
    assert "Stundenzettel" in (
        await ZeitbuchungRepo(db_sz).hat_gobd_notiz_sperre(tenant_id=tid, buchung=buchung) or ""
    )

    # 4. Offen -> None
    db_open = FakeQueueDb([FakeScalarResult([]), FakeScalarResult([]), FakeScalarResult([])])
    assert await ZeitbuchungRepo(db_open).hat_gobd_notiz_sperre(tenant_id=tid, buchung=buchung) is None


@pytest.mark.asyncio
async def test_zeitbuchung_notiz_schema_und_bauakte_regiebericht_felder():
    from pydantic import ValidationError
    from app.models.buchung_schemas import ZeitbuchungNotizUpdate
    from app.services.bauakte_service import lade_bauakte_uebersicht

    schema = ZeitbuchungNotizUpdate.model_json_schema()
    assert any(opt.get("required") for opt in schema.get("anyOf", []))
    with pytest.raises(ValidationError):
        ZeitbuchungNotizUpdate()

    tid, oid = uuid4(), uuid4()
    auftrag = SimpleNamespace(
        id=oid,
        name="Kita",
        nummer="AUF-1",
        kunde="Stadt",
        adresse="Weg 1",
        status="aktiv",
        typ="kunde",
        start_datum=None,
        ende_datum=None,
        budget_stunden=Decimal("100.0"),
    )
    rb = SimpleNamespace(
        id=uuid4(),
        bericht_nummer="RG-2026-001",
        titel="Abnahme Nord",
        status="offen",
        kunden_notiz="Freigegeben",
        unterschrift_zeitpunkt=None,
        created_at=datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc),
    )
    db = FakeQueueDb([FakeScalarResult([]), FakeScalarResult([]), FakeScalarResult([rb])])
    out = await lade_bauakte_uebersicht(db, tenant_id=tid, auftrag=auftrag, is_backoffice=False)
    assert out["auftrag"]["budget_stunden"] is None  # Kaufmaennisch maskiert
    assert out["regieberichte"][0]["bericht_nummer"] == "RG-2026-001"
    assert out["regieberichte"][0]["titel"] == "Abnahme Nord"


@pytest.mark.asyncio
async def test_lohn_export_vorschau_mit_ueberstunden_und_retro_delta_ohne_doppelschluessel():
    from app.services.analytics_service import AnalyticsBericht
    from app.services.lohn_export_profile import Kopfdaten, get_profil
    from app.services.lohn_export_service import LohnExportService

    tid, tim_id = uuid4(), uuid4()
    tim_kz = SimpleNamespace(
        user_id=tim_id,
        name="Tim Klein",
        personalnummer="1006",
        kolonne_id=None,
        soll_stunden=Decimal("160.00"),
        ist_stunden=Decimal("164.00"),
        saldo_stunden=Decimal("4.00"),
        kumulativ_saldo_stunden=Decimal("4.00"),
        urlaub_stunden=Decimal("0.00"),
        krank_stunden=Decimal("0.00"),
        nacht_stunden=Decimal("0.00"),
        sonntag_stunden=Decimal("0.00"),
        feiertag_stunden=Decimal("0.00"),
        ist_festgehalt=False,
    )
    bericht = AnalyticsBericht(
        zeitraum_typ="monat",
        zeitraum_label="Dezember 2026",
        von=date(2026, 12, 1),
        bis=date(2026, 12, 31),
        kennzahlen=(tim_kz,),
        summe=SimpleNamespace(),
        serie=(),
        hinweise=(),
        gesamt_mitarbeiter=1,
    )
    delta = SimpleNamespace(
        user_id=tim_id,
        lohnart="1001",
        ursprung_jahr=2026,
        ursprung_monat=11,
        stunden_delta=Decimal("2.00"),
    )

    class StubRepo:
        async def hole_mandant_mappings(self, _t):
            return []

        async def hole_bestand(self, _t, _v, _b):
            return {}

        async def hole_retro_deltas(self, _t, *, jahr, monat, user_ids):
            assert (jahr, monat) == (2026, 12)
            assert tim_id in user_ids
            return [delta]

    svc = LohnExportService(SimpleNamespace())
    svc.repo = StubRepo()
    svc._bericht = AsyncMock(return_value=bericht)
    user = SimpleNamespace(user_id=uuid4(), tenant_id=tid)

    res = await svc.vorschau(
        tenant_id=tid,
        current_user=user,
        profil=get_profil("DATEV_LODAS"),
        zeitraum_typ="monat",
        stichtag=date(2026, 12, 12),
        kopf=Kopfdaten(beraternummer="1234", mandantennummer="10", mandant="Mustermann"),
    )
    assert res["format_fehler"] == []
    assert any("Nachberechnung 2026-11" in p["bezeichnung"] for p in res["positionen"])
    assert any(p["lohnart"] == "1001" and p["wert"] == "4.00" for p in res["positionen"])


@pytest.mark.asyncio
async def test_bauakte_ordner_normalisierung_verschieben_und_gobd_storno():
    from app.models.audit_change_history import AuditChangeHistory
    from app.models.wave3a import AuftragAkteEintrag, AuftragDokument
    from app.services.bauakte_service import (
        dokument_ordner_aendern,
        dokument_stornieren,
        normalisiere_ordner,
    )

    assert normalisiere_ordner("  Pläne & Statik  ") == "Pläne & Statik"
    assert normalisiere_ordner("../../etc/passwd") == "--etc-passwd"
    assert normalisiere_ordner("   ") == "Allgemein"
    assert len(normalisiere_ordner("X" * 120)) == 80

    tid, aid, uploader_id, other_id, admin_id, dok_id = (
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
    )
    dok = AuftragDokument(
        id=dok_id,
        tenant_id=tid,
        auftrag_id=aid,
        uploaded_by=uploader_id,
        datei_typ="pdf",
        datei_name="grundriss.pdf",
        mime_type="application/pdf",
        groesse_bytes=1234,
        raw_storage_key="k",
        raw_sha256="a" * 64,
        ordner="Allgemein",
        is_storniert=False,
    )
    eintrag = AuftragAkteEintrag(
        id=uuid4(),
        tenant_id=tid,
        auftrag_id=aid,
        author_user_id=uploader_id,
        typ="pdf_dokument",
        sichtbarkeit="intern",
        inhalt_text="Bauplan hochgeladen",
        dokument_id=dok_id,
        is_storniert=False,
    )

    class AuditDb(FakeQueueDb):
        def __init__(self, results):
            super().__init__(results)
            self.added = []
            self.flushed = False

        def add(self, obj):
            self.added.append(obj)

        async def flush(self):
            self.flushed = True

    # Unrelated worker cannot move folder
    with pytest.raises(HTTPException) as exc_move:
        await dokument_ordner_aendern(
            AuditDb([FakeScalarResult([dok])]),
            tenant_id=tid,
            auftrag_id=aid,
            dok_id=dok_id,
            ordner="Abnahme",
            actor_user_id=other_id,
            actor_role="mitarbeiter",
            is_backoffice=False,
        )
    assert exc_move.value.status_code == 403

    # Uploader can move folder & writes AuditChangeHistory
    db_move = AuditDb([FakeScalarResult([dok])])
    moved = await dokument_ordner_aendern(
        db_move,
        tenant_id=tid,
        auftrag_id=aid,
        dok_id=dok_id,
        ordner="Pläne & Statik",
        actor_user_id=uploader_id,
        actor_role="mitarbeiter",
        is_backoffice=False,
    )
    assert moved.ordner == "Pläne & Statik"
    assert any(isinstance(o, AuditChangeHistory) and o.action == "MOVE_FOLDER" for o in db_move.added)

    # Unrelated worker cannot storno
    with pytest.raises(HTTPException) as exc_storno:
        await dokument_stornieren(
            AuditDb([FakeScalarResult([dok])]),
            tenant_id=tid,
            auftrag_id=aid,
            dok_id=dok_id,
            actor_user_id=other_id,
            actor_role="mitarbeiter",
            is_backoffice=False,
            grund="Falscher Upload",
        )
    assert exc_storno.value.status_code == 403

    # Backoffice storno syncs linked entry and writes AuditChangeHistory
    db_storno = AuditDb([FakeScalarResult([dok]), FakeScalarResult([eintrag])])
    storned = await dokument_stornieren(
        db_storno,
        tenant_id=tid,
        auftrag_id=aid,
        dok_id=dok_id,
        actor_user_id=admin_id,
        actor_role="admin",
        is_backoffice=True,
        grund="Falscher Plan hochgeladen",
    )
    assert storned.is_storniert is True
    assert storned.storno_grund == "Falscher Plan hochgeladen"
    assert storned.storniert_von == admin_id
    assert eintrag.is_storniert is True
    assert eintrag.storno_grund == "Falscher Plan hochgeladen"
    assert sum(1 for o in db_storno.added if isinstance(o, AuditChangeHistory) and o.action == "STORNO") == 2

    # Repeat storno fails with 409 Conflict
    with pytest.raises(HTTPException) as exc_dup:
        await dokument_stornieren(
            AuditDb([FakeScalarResult([dok])]),
            tenant_id=tid,
            auftrag_id=aid,
            dok_id=dok_id,
            actor_user_id=admin_id,
            actor_role="admin",
            is_backoffice=True,
            grund="Nochmals stornieren",
        )
    assert exc_dup.value.status_code == 409


def test_build_audit_verlauf_deduplicates_cascaded_storno_pair() -> None:
    """Kaskadierte STORNO-Eintraege zu einem Dokument erscheinen nicht doppelt im Verlauf."""
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from uuid import uuid4

    from app.services.bauakte_service import _build_audit_verlauf

    dok_id = uuid4()
    ent_id = uuid4()
    actor_id = uuid4()
    now = datetime.now(timezone.utc)

    eintrag = SimpleNamespace(id=ent_id, dokument_id=dok_id)
    dok_row = SimpleNamespace(
        id=uuid4(),
        entity_type="auftrag_dokument",
        entity_id=str(dok_id),
        action="STORNO",
        actor_user_id=actor_id,
        actor_role="admin",
        reason="Doppelaufnahme ersetzt",
        changed_fields=["is_storniert"],
        changed_at_utc=now,
    )
    ent_row = SimpleNamespace(
        id=uuid4(),
        entity_type="auftrag_akte_eintrag",
        entity_id=str(ent_id),
        action="STORNO",
        actor_user_id=actor_id,
        actor_role="admin",
        reason="Doppelaufnahme ersetzt",
        changed_fields=["is_storniert"],
        changed_at_utc=now,
    )
    standalone_row = SimpleNamespace(
        id=uuid4(),
        entity_type="auftrag_akte_eintrag",
        entity_id=str(uuid4()),
        action="STORNO",
        actor_user_id=actor_id,
        actor_role="admin",
        reason="Notiz korrigiert",
        changed_fields=["is_storniert"],
        changed_at_utc=now,
    )

    verlauf = _build_audit_verlauf(
        audit_rows=[dok_row, ent_row, standalone_row],
        eintraege=[eintrag],
        dok_name_by_str={str(dok_id): "aufmass.png"},
        eintrag_label_by_str={str(ent_id): "aufmass.png"},
        namen={actor_id: "Sabine Mustermann"},
    )
    assert len(verlauf) == 2
    assert verlauf[0]["entity_type"] == "auftrag_dokument"
    assert verlauf[0]["entity_label"] == "aufmass.png"
    assert verlauf[1]["reason"] == "Notiz korrigiert"
