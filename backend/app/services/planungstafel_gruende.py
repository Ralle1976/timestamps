"""
TimeStamps Backend - Planungstafel: Gruende (Planer 2.0, Slice 2)

Die Satzbausteine, mit denen Woche kopieren und Ersatz-Vorschlag
erzaehlen, warum ein Einsatz nicht uebernommen werden kann oder wer ihn
nicht uebernehmen darf. Eine Abwesenheit nennt nur ihren Typ (Urlaub,
Krank …) — nie den Antraggrund (Art. 9 DSGVO).
"""
from app.services.planungstafel_ressourcen import TYP_LABELS

# Den harten Konflikten von pruefe_konflikte nachgestellt; das Board nennt
# dieselben Faelle, aber mit Slot statt Uhrzeit.
KONFLIKT_TEXT = {
    "doppelbelegung": "Doppelbelegung: {name} ist am {tag} zu dieser Zeit bereits eingeteilt",
    "maschinenkonflikt": "Maschinenkonflikt: die Maschine ist am {tag} zu dieser Zeit bereits belegt",
    "ruhezeit": "Ruhezeit: weniger als 11 h vor dem Einsatz am {tag} für {name}",
}


def konflikt_text(typ: str, *, name: str, tag) -> str:
    return KONFLIKT_TEXT[typ].format(name=name, tag=tag.strftime("%d.%m.%Y"))


def abwesenheit_text(abwesenheit, name: str) -> str:
    label = TYP_LABELS.get(abwesenheit.typ, abwesenheit.typ)
    if abwesenheit.von_datum == abwesenheit.bis_datum:
        return f"{label}: {name} ist am {abwesenheit.von_datum:%d.%m.%Y} abwesend"
    return (
        f"{label}: {name} ist vom {abwesenheit.von_datum:%d.%m.%Y} "
        f"bis {abwesenheit.bis_datum:%d.%m.%Y} abwesend"
    )
