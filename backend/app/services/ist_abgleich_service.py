"""
TimeStamps Backend - Ist-Abgleich Service (D1)

Orchestriert den Recalc: holt Stempel-Rohdaten + Kalender + Abwesenheiten,
berechnet je lokalem Kalendertag (Europe/Berlin) das arbeitstag-Aggregat
(pure Logik in ist_abgleich_tag) und schreibt es idempotent via ON CONFLICT,
zusammen mit dem monatlichen Fortschluss des arbeitszeitkonto und einem
AuditLog-Eintrag je Recalc in derselben Transaktion.

Regeln:
- Rundung: Per-Tenant aus tenant_settings.rundung, Fallback globales
  settings.DEFAULT_RUNDUNG; der Typ wird je Tag als Snapshot gespeichert.
- Saldierung: Arbeit schlägt Abwesenheit, dann Krankheit (Anzeige genügt,
  §5 EFZG), dann genehmigter Urlaub, dann Feiertag, sonst frei.
- Ein fehlender Arbeitszeitkalender blockiert den Recalc nicht (Soll=0).
"""
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.tenant import TenantSettings
from app.models.zeiteintrag import Zeiteintrag
from app.repositories.antrag_repo import AntragRepo
from app.repositories.arbeitstag_repo import ArbeitstagRepo
from app.repositories.audit_repo import AuditRepo
from app.repositories.stundenzettel_repo import StundenzettelRepo
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.services.ist_abgleich_tag import (  # noqa: F401 — Vertrag des Moduls
    berechne_tag,
    lokales_datum,
    lokale_mitternacht,
    paare_pausen,
    paare_schichten,
)
from app.services.soll_arbeitszeit_service import (
    SollArbeitszeitService,
    soll_stunden_fuer_zeitraum,
)
from app.utils.rundung import RundungsTyp

# Status, unter denen ein Abwesenheitstag saldiert wird
_URLAUB_STATUS = ("genehmigt",)
_KRANK_STATUS = ("genehmigt", "angezeigt")


class IstAbgleichService:
    """Recalc von arbeitstag + arbeitszeitkonto aus den Stempel-Rohdaten."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.tag_repo = ArbeitstagRepo(session)
        self.zeit_repo = ZeiteintragRepo(session)
        self.antrag_repo = AntragRepo(session)
        self.zettel_repo = StundenzettelRepo(session)
        self.soll = SollArbeitszeitService(session)
        self.audit = AuditRepo(session)

    async def _lade_rundung(self, tenant_id: UUID) -> RundungsTyp:
        """Per-Tenant-Rundung aus tenant_settings, Fallback globales Setting."""
        result = await self.session.execute(
            select(TenantSettings.rundung).where(
                TenantSettings.tenant_id == tenant_id
            )
        )
        wert = result.scalar_one_or_none()
        try:
            return RundungsTyp(wert) if wert else RundungsTyp(settings.DEFAULT_RUNDUNG)
        except ValueError:
            return RundungsTyp(settings.DEFAULT_RUNDUNG)

    async def recalc_bereich(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        von: date,
        bis: date,
        grund: str,
        ausloeser_user_id: Optional[UUID] = None,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Berechnet alle Tage in [von, bis] neu und fortschreibt die Monate.

        Idempotent: gleiche Stempel => gleiche arbeitstag-Zeilen (ON CONFLICT
        Update) => gleiche Kontowerte. AuditLog je Recalc in derselben
        Transaktion (Commit beim Aufrufer).
        """
        if von > bis:
            raise ValueError("von muss <= bis sein")

        rundung = await self._lade_rundung(tenant_id)

        kalender = await self.soll.lade_kalender(tenant_id=tenant_id)
        feiertage = await self.soll.lade_feiertage(tenant_id=tenant_id)
        arbeitstage = kalender.arbeitstage_liste if kalender else []
        tages_soll = kalender.tages_soll if kalender else Decimal("0.00")
        soll_wochenstunden = (
            Decimal(kalender.soll_wochenstunden) if kalender else Decimal("0.00")
        )

        abwesenheiten = await self.antrag_repo.list_abwesenheiten(
            tenant_id=tenant_id,
            user_id=user_id,
            typen=["urlaub", "krank"],
            von=von,
            bis=bis,
        )

        # MS 13: approved time sheets are a second data source of this recalc.
        # They carry net hours only (no clock times), so a day without stamps
        # and with approved hours becomes a manual work day - never a
        # synthetic shift. A day with stamps wins (the sheet refused it).
        zettel_summen = await self.zettel_repo.freigegebene_tagesummen(
            tenant_id=tenant_id, user_id=user_id, von=von, bis=bis
        )

        # Fenster mit Vorlauf: ein 'gehen' nach Mitternacht gehört zur
        # Schicht des Vortags; +2 Tage Puffer für Nachtschicht-Enden.
        # Seitenweise lesen statt mit einer Obergrenze: ein Recalc über
        # mehrere Jahre hat mehr als 5000 Events, und ein stiller Deckel
        # haette die aeltesten Tage auf 0 gerechnet.
        eintraege: List[Zeiteintrag] = []
        seite = 2000
        offset = 0
        while True:
            batch = await self.zeit_repo.list_for_user(
                tenant_id=tenant_id,
                user_id=user_id,
                von_datum=lokale_mitternacht(von) - timedelta(days=1),
                bis_datum=lokale_mitternacht(bis) + timedelta(days=2),
                limit=seite,
                offset=offset,
            )
            eintraege.extend(batch)
            if len(batch) < seite:
                break
            offset += seite
        schichten, anomalien = paare_schichten(eintraege)
        pausen = paare_pausen(eintraege)

        schichten_pro_tag: Dict[date, list] = {}
        for s, e in schichten:
            schichten_pro_tag.setdefault(lokales_datum(s), []).append((s, e))
        anomalien_pro_tag: Dict[date, List[str]] = {}
        for a in anomalien:
            stempel = datetime.fromisoformat(a.split(":", 1)[1])
            anomalien_pro_tag.setdefault(lokales_datum(stempel), []).append(a)

        tage = 0
        tag = von
        while tag <= bis:
            werte = berechne_tag(
                schichten=schichten_pro_tag.get(tag, []),
                pausen=pausen,
                rundung=rundung,
            )
            werte["rundung_typ"] = rundung.value
            werte["soll_stunden"] = soll_stunden_fuer_zeitraum(
                arbeitstage=arbeitstage,
                soll_wochenstunden=soll_wochenstunden,
                tages_soll=tages_soll,
                feiertage=feiertage,
                von=tag,
                bis=tag,
            )
            werte["saldierung_typ"] = self._saldierung_typ(
                tag=tag,
                hat_schichten=bool(schichten_pro_tag.get(tag)),
                feiertage=feiertage,
                abwesenheiten=abwesenheiten,
            )
            werte["quelle"] = "stempel"
            werte["anomalien"] = anomalien_pro_tag.get(tag) or None
            zettel_sek = zettel_summen.get(tag)
            if zettel_sek and not schichten_pro_tag.get(tag):
                werte["brutto_sek"] = 0
                werte["pausen_sek"] = 0
                werte["netto_sek"] = zettel_sek
                werte["netto_gerundet_sek"] = zettel_sek
                werte["quelle"] = "manuell"
                werte["saldierung_typ"] = "arbeit"

            await self.tag_repo.upsert_tag(
                tenant_id=tenant_id, user_id=user_id, tag=tag, werte=werte
            )
            tage += 1
            tag += timedelta(days=1)

        monate = await self._fortschreibe_konten(
            tenant_id=tenant_id, user_id=user_id, von=von, bis=bis
        )

        await self.audit.log(
            tenant_id=tenant_id,
            user_id=ausloeser_user_id,
            aktion="ist_abgleich_recalc",
            entitaet_typ="arbeitstag",
            entitaet_id=user_id,
            neuer_wert={
                "von": von.isoformat(),
                "bis": bis.isoformat(),
                "tage": tage,
                "monate": [m.isoformat() for m in monate],
                "grund": grund,
                "rundung_typ": rundung.value,
            },
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )

        return {"von": von, "bis": bis, "tage": tage, "monate": monate}

    @staticmethod
    def _saldierung_typ(
        *,
        tag: date,
        hat_schichten: bool,
        feiertage: set,
        abwesenheiten: list,
    ) -> str:
        """Priorität: Arbeit schlägt Abwesenheit (gearbeitet ist gearbeitet),
        dann Krankheit (Anzeige genügt, §5 EFZG), dann genehmigter Urlaub,
        dann Feiertag, sonst frei."""
        if hat_schichten:
            return "arbeit"
        for a in abwesenheiten:
            if not (a.von_datum <= tag <= a.bis_datum):
                continue
            if a.typ == "krank" and a.status in _KRANK_STATUS:
                return "krank"
            if a.typ == "urlaub" and a.status in _URLAUB_STATUS:
                return "urlaub"
        if tag in feiertage:
            return "feiertag"
        return "frei"

    async def _fortschreibe_konten(
        self, *, tenant_id: UUID, user_id: UUID, von: date, bis: date
    ) -> List[date]:
        """Arbeitszeitkonto je betroffenem Monat aus arbeitstag fortschreiben."""
        monate = sorted({date(d.year, d.month, 1) for d in _monatstage(von, bis)})
        for monat in monate:
            agg = await self.tag_repo.aggregate_monat(
                tenant_id=tenant_id, user_id=user_id, monat=monat
            )
            await self.tag_repo.upsert_konto(
                tenant_id=tenant_id,
                user_id=user_id,
                monat=monat,
                soll_stunden=agg["soll_stunden"],
                ist_stunden=agg["ist_stunden"],
                urlaub_stunden=agg["urlaub_stunden"],
                krank_stunden=agg["krank_stunden"],
            )
        return monate


def _monatstage(von: date, bis: date) -> List[date]:
    """Alle Kalendertage in [von, bis] (inklusive)."""
    tage = []
    tag = von
    while tag <= bis:
        tage.append(tag)
        tag += timedelta(days=1)
    return tage
