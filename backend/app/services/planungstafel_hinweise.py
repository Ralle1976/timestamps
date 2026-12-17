"""
TimeStamps Backend - Planungstafel: Hinweise (Planer 2.0, Slice 2)

GET /planungstafel/hinweise — Hinweise an einzelnen Einsaetzen, die das
Board nicht sieht: eine Maschine mit Bedienpflicht ohne qualifizierten
Bediener am selben Auftrag und Tag, und ein Einsatz ausserhalb des
Sichtbarkeits-Horizonts seines Mitarbeiters. Reine Lese-Sicht ohne
Konsequenz — ein Hinweis blockiert nichts. Wegezeit liefert weiter das
Board.
"""
from datetime import date, timedelta
from uuid import UUID

from app.models.planung_einstellung import STANDARD_HORIZONT_TAGE
from app.models.planungstafel_assistent_schemas import (
    HinweiseResponse,
    HinweisOut,
)
from app.models.planungstafel_schemas import BOARD_LIMIT_DAYS
from app.repositories.planungstafel_assistent_repo import PlanungstafelAssistentRepo
from app.repositories.planungstafel_repo import PlanungstafelRepo
from app.services.planungstafel_bedienpflicht import (
    bediener_konflikte,
    index_je_auftrag_tag,
    pflichten_index,
)
from app.services.planungstafel_ressourcen import PlanungstafelFehler


async def hinweise_laden(
    repo: PlanungstafelRepo,
    ass: PlanungstafelAssistentRepo,
    *,
    tenant_id: UUID,
    von: date,
    bis: date,
    heute: date | None = None,
) -> HinweiseResponse:
    if bis < von:
        raise PlanungstafelFehler("bis muss auf oder hinter von liegen", 422)
    if (bis - von).days > BOARD_LIMIT_DAYS:
        raise PlanungstafelFehler(f"Zeitraum auf {BOARD_LIMIT_DAYS} Tage begrenzt", 422)

    einsaetze = [
        e for e in await repo.list_einsaetze(tenant_id=tenant_id, von=von, bis=bis)
        if e.status != "abgesagt"
    ]
    hinweise: list[HinweisOut] = []
    if not einsaetze:
        return HinweiseResponse(von=von, bis=bis, hinweise=hinweise)

    # Bedienpflicht: Nachweise nur lesen, wenn ueberhaupt eine Maschine mit
    # Pflicht im Zeitraum steht.
    pflichten = pflichten_index(await ass.list_bedienerpflichten(tenant_id=tenant_id))
    if any(e.ressource_id in pflichten and e.auftrag_id is not None for e in einsaetze):
        je_auftrag_tag = index_je_auftrag_tag(einsaetze)
        ids = list({e.mitarbeiter_id for e in einsaetze if e.mitarbeiter_id is not None})
        nachweise = {
            r.mitarbeiter_id: r
            for r in await ass.list_mitarbeiter_ressourcen(
                tenant_id=tenant_id, mitarbeiter_ids=ids,
            )
            if r.mitarbeiter_id is not None
        }
        for e in einsaetze:
            if e.ressource_id not in pflichten or e.auftrag_id is None:
                continue
            bediener = [
                nachweise[x.mitarbeiter_id]
                for x in je_auftrag_tag[(e.auftrag_id, e.datum)]
                if x.mitarbeiter_id in nachweise
            ]
            konflikte = bediener_konflikte([pflichten[e.ressource_id]], bediener, e.datum)
            if konflikte:
                hinweise.append(HinweisOut(
                    typ="qualifikation", einsatz_id=e.id, text=konflikte[0].meldung,
                ))

    # Horizont: Kolonnen-Wert vor Mandanten-Wert vor Standard
    stichtag = heute or date.today()
    horizonte = {
        zeile.kolonne_id: zeile.sichtbarkeits_horizont_tage
        for zeile in await ass.list_plan_einstellungen(tenant_id=tenant_id)
    }
    mandant_horizont = horizonte.get(None)
    mitarbeiter = {m.id: m for m in await repo.list_mitarbeiter(tenant_id=tenant_id)}
    for e in einsaetze:
        if e.mitarbeiter_id not in mitarbeiter:
            continue  # deaktivierte Mitarbeiter haben keinen Horizont mehr
        m = mitarbeiter[e.mitarbeiter_id]
        tage = horizonte.get(m.kolonne_id, mandant_horizont) or STANDARD_HORIZONT_TAGE
        grenze = stichtag + timedelta(days=tage)
        if e.datum > grenze:
            hinweise.append(HinweisOut(
                typ="horizont", einsatz_id=e.id,
                text=(
                    f"Außerhalb des Horizonts: {m.name} sieht freigegebene Termine "
                    f"{tage} Tage voraus (bis {grenze:%d.%m.%Y}), "
                    f"der Einsatz liegt am {e.datum:%d.%m.%Y}."
                ),
            ))
    return HinweiseResponse(von=von, bis=bis, hinweise=hinweise)
