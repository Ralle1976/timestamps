"""Demo-Seed Wave 3A: Zwei-Ebenen-Notizen, Festgehalt-Schutz, Retro-Delta & Auftrags-Bauakte."""
from __future__ import annotations

import hashlib
import io
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Dict, List
from uuid import uuid4
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auftrag import Auftrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.tenant import Tenant
from app.models.wave3a import AuftragAkteEintrag, AuftragDokument, MonatsRetroDelta
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag
from app.services.bauakte_service import bauakte_root

BERLIN_TZ = ZoneInfo("Europe/Berlin")


def _render_bau_foto_pair() -> tuple[bytes, bytes]:
    """Erzeugt realistisches Baustellen-Messfoto (Rohbild + geschwaerzte Vorschau)."""
    w, h = 640, 360
    raw = Image.new("RGB", (w, h), (236, 233, 224))
    draw = ImageDraw.Draw(raw)
    # Hallenboden & Fundamentkontur
    draw.rectangle([40, 230, 600, 320], fill=(180, 174, 162), outline=(28, 27, 24), width=3)
    # Rohbau-Wand & Stahltraeger
    draw.rectangle([90, 90, 290, 230], fill=(214, 108, 62), outline=(28, 27, 24), width=3)
    draw.rectangle([290, 120, 520, 230], fill=(196, 189, 175), outline=(28, 27, 24), width=3)
    draw.line([90, 90, 520, 90], fill=(30, 58, 138), width=5)
    # Kennzeichen-/Personen-Bereich unten rechts (im Rohbild sichtbar, in Vorschau DSGVO-geschwaerzt)
    draw.rectangle([430, 245, 585, 305], fill=(255, 255, 255), outline=(28, 27, 24), width=2)
    draw.text((442, 266), "KFZ: MS-ZR 402", fill=(28, 27, 24))
    draw.text((60, 42), "Kita Sonnenblume · Rohbau EG Achse A-D", fill=(28, 27, 24))

    raw_buf = io.BytesIO()
    raw.save(raw_buf, format="PNG")
    raw_bytes = raw_buf.getvalue()

    prev = raw.copy()
    p_draw = ImageDraw.Draw(prev)
    # Markierungspfeil / Pruefrahmen + DSGVO-Schwaerzung
    p_draw.rectangle([285, 82, 526, 102], outline=(220, 38, 38), width=4)
    p_draw.text((290, 62), "Stahltraeger IPE 240 geprueft", fill=(185, 28, 28))
    p_draw.rectangle([426, 241, 589, 309], fill=(15, 23, 42), outline=(255, 255, 255), width=2)
    p_draw.text((448, 268), "DSGVO SCHWARZ", fill=(255, 255, 255))

    prev_buf = io.BytesIO()
    prev.save(prev_buf, format="PNG")
    return raw_bytes, prev_buf.getvalue()


def _render_bauplan_pdf(auftrag_name: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=0, invariant=1)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, 780, f"Bauplan & Montagefreigabe — {auftrag_name}")
    c.setFont("Helvetica", 11)
    c.drawString(50, 750, "Geschoss: Erdgeschoss Nordfluegel · Statik-Nachtrag IPE 240")
    c.rect(50, 460, 480, 240)
    c.drawString(70, 580, "Achse A - D: Bewehrungsmatte Q335A doppellagig verlegen")
    c.showPage()
    c.save()
    return buf.getvalue()


async def seed_wave3a_daten(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    auftraege: List[Auftrag],
    zeiteintraege: List[Zeiteintrag],
    today: date,
) -> Dict[str, int]:
    """Befuellt Demo-Mandant mit Wave-3A-Fachdaten (Festgehalt, 2-Ebenen-Notizen, Retro-Delta, Bauakte)."""
    if not employees:
        return {"retro_deltas": 0, "bauakte_dokumente": 0, "bauakte_eintraege": 0}

    now = datetime.now(timezone.utc)
    admin = employees[0]
    markus = employees[1] if len(employees) > 1 else admin
    lukas = employees[2] if len(employees) > 2 else admin
    anna = employees[3] if len(employees) > 3 else admin
    tim = employees[5] if len(employees) > 5 else admin
    silke = employees[7] if len(employees) > 7 else admin

    # 1. Silke Bauer auf Festgehalt-Schutz (§5.3 Doppelzahlungsschutz) setzen
    silke.ist_festgehalt = True

    # 2. Zwei-Ebenen-Notizen auf Zeitbuchung & Zeiteintrag von Lukas Becker
    lukas_eintraege = [z for z in zeiteintraege if z.user_id == lukas.id]
    if lukas_eintraege:
        lukas_eintraege[-1].intern_notiz = "Rueckfrage Polier: Kran-Standzeit im Protokoll festhalten"
        lukas_eintraege[-1].kunden_leistungsbeschreibung = "Fundament- und Schalungsarbeiten Bauabschnitt 1"

    auftrag_nord = auftraege[0] if auftraege else None
    gestern = today - timedelta(days=1)
    while gestern.weekday() >= 5:
        gestern -= timedelta(days=1)

    if auftrag_nord is not None:
        zb = Zeitbuchung(
            tenant_id=tenant.id,
            user_id=lukas.id,
            auftrag_id=auftrag_nord.id,
            start_zeit=datetime.combine(gestern, time(8, 0), tzinfo=BERLIN_TZ),
            end_zeit=datetime.combine(gestern, time(12, 30), tzinfo=BERLIN_TZ),
            notiz="Materialverbrauch 12 Saecke Estrich",
            intern_notiz="Materialverbrauch 12 Saecke Estrich + Lieferantenbeleg abgeheftet",
            kunden_leistungsbeschreibung="Bewehrung & Schalung Kita Nordfluegel montiert",
            is_storniert=False,
        )
        db.add(zb)

    # 3. Monatsabschluesse & signiertes Nachberechnungs-Delta aus Vormonat (R7 / D6)
    vormonat_tag = date(today.year, today.month, 1) - timedelta(days=1)
    ursprung_jahr, ursprung_monat = vormonat_tag.year, vormonat_tag.month
    abschluss_tim_vormonat = Monatsabschluss(
        tenant_id=tenant.id,
        user_id=tim.id,
        jahr=ursprung_jahr,
        monat=ursprung_monat,
        stufe="lohn",
        freigabe_am=now - timedelta(days=6),
        geprueft_am=now - timedelta(days=5),
        geprueft_von=admin.id,
        arbzg_verstoesse_bestaetigt=True,
        festgeschrieben_am=now - timedelta(days=4),
        festgeschrieben_von=admin.id,
    )
    abschluss_anna_aktuell = Monatsabschluss(
        tenant_id=tenant.id,
        user_id=anna.id,
        jahr=today.year,
        monat=today.month,
        stufe="vorgesetzt",
        freigabe_am=now - timedelta(days=2),
        geprueft_am=now - timedelta(days=1),
        geprueft_von=admin.id,
        arbzg_verstoesse_bestaetigt=True,
    )
    delta_tim = MonatsRetroDelta(
        tenant_id=tenant.id,
        user_id=tim.id,
        ursprung_jahr=ursprung_jahr,
        ursprung_monat=ursprung_monat,
        ziel_jahr=today.year,
        ziel_monat=today.month,
        datum=date(ursprung_jahr, ursprung_monat, min(15, vormonat_tag.day)),
        lohnart="1001",
        stunden_delta=Decimal("2.00"),
        grund="Nachtrag Baustellensicherung nach Monatsabschluss",
        erstellt_von=admin.id,
    )
    db.add_all([abschluss_tim_vormonat, abschluss_anna_aktuell, delta_tim])

    # 4. Auftrags-Bauakte auf Auftrag #1 (Foto + DSGVO-Schwaerzung + Bauplan-PDF + Projekt-Chat)
    dok_count = 0
    eintrag_count = 0
    if auftrag_nord is not None:
        rel_dir = f"{tenant.id}/{auftrag_nord.id}"
        target_dir = bauakte_root() / str(tenant.id) / str(auftrag_nord.id)
        target_dir.mkdir(parents=True, exist_ok=True)

        raw_png, prev_png = _render_bau_foto_pair()
        raw_name = f"{uuid4().hex}_raw.png"
        prev_name = f"{uuid4().hex}_prev.png"
        (target_dir / raw_name).write_bytes(raw_png)
        (target_dir / prev_name).write_bytes(prev_png)

        foto_dok = AuftragDokument(
            id=uuid4(),
            tenant_id=tenant.id,
            auftrag_id=auftrag_nord.id,
            uploaded_by=lukas.id,
            datei_typ="foto",
            datei_name="Rohbau_Nordfluegel_Stahltraeger.png",
            mime_type="image/png",
            groesse_bytes=len(raw_png),
            raw_storage_key=f"{rel_dir}/{raw_name}",
            raw_sha256=hashlib.sha256(raw_png).hexdigest(),
            preview_storage_key=f"{rel_dir}/{prev_name}",
            preview_sha256=hashlib.sha256(prev_png).hexdigest(),
            annotation_json={"version": 1, "tools": ["rect", "text", "redact"], "has_redaction": True},
            enthaelt_schwaerzung=True,
            sichtbarkeit="kundenrelevant",
            lesebestaetigungen_json=[],
        )
        db.add(foto_dok)
        await db.flush()
        dok_count += 1

        pdf_bytes = _render_bauplan_pdf(auftrag_nord.name)
        pdf_name = f"{uuid4().hex}_raw.pdf"
        (target_dir / pdf_name).write_bytes(pdf_bytes)
        pdf_dok = AuftragDokument(
            id=uuid4(),
            tenant_id=tenant.id,
            auftrag_id=auftrag_nord.id,
            uploaded_by=admin.id,
            datei_typ="pdf",
            datei_name="Bauplan_Kita_Sonnenblume_EG.pdf",
            mime_type="application/pdf",
            groesse_bytes=len(pdf_bytes),
            raw_storage_key=f"{rel_dir}/{pdf_name}",
            raw_sha256=hashlib.sha256(pdf_bytes).hexdigest(),
            enthaelt_schwaerzung=False,
            sichtbarkeit="intern",
            lesebestaetigungen_json=[
                {
                    "user_id": str(markus.id),
                    "name": markus.name,
                    "zeitpunkt_utc": (now - timedelta(hours=3)).isoformat(),
                }
            ],
        )
        db.add(pdf_dok)
        await db.flush()
        dok_count += 1

        eintraege = [
            AuftragAkteEintrag(
                id=uuid4(),
                tenant_id=tenant.id,
                auftrag_id=auftrag_nord.id,
                author_user_id=markus.id,
                typ="nachricht",
                sichtbarkeit="intern",
                titel="Statik-Hinweis",
                inhalt_text="Stahltraeger IPE 240 vor Betonage geprueft; Abnahmeplan liegt als PDF bei.",
            ),
            AuftragAkteEintrag(
                id=uuid4(),
                tenant_id=tenant.id,
                auftrag_id=auftrag_nord.id,
                author_user_id=lukas.id,
                typ="foto",
                sichtbarkeit="kundenrelevant",
                titel="Beweisfoto Stahltraeger (DSGVO-geschwaerzt)",
                inhalt_text="Foto der Rohbau-Montage hochgeladen; KFZ-Bereich geschwaerzt.",
                dokument_id=foto_dok.id,
            ),
            AuftragAkteEintrag(
                id=uuid4(),
                tenant_id=tenant.id,
                auftrag_id=auftrag_nord.id,
                author_user_id=admin.id,
                typ="pdf_dokument",
                sichtbarkeit="intern",
                titel="Bauplan EG Nordfluegel",
                inhalt_text="Aktualisierter Bewehrungsplan EG abgelegt.",
                dokument_id=pdf_dok.id,
            ),
        ]
        db.add_all(eintraege)
        eintrag_count = len(eintraege)

    await db.flush()
    return {
        "retro_deltas": 1,
        "bauakte_dokumente": dok_count,
        "bauakte_eintraege": eintrag_count,
    }
