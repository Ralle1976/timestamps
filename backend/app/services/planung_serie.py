"""
TimeStamps Backend - Serientermine (MS 9, ohne DB)

Turns an RRULE into concrete occurrences. The rule walks the local wall
clock (naive) and every occurrence is then placed in Europe/Berlin on its
own, so a 07:00 series stays at 07:00 across the DST switches.
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import List, Mapping, Optional, Sequence, Set

from dateutil.rrule import rrule, rrulestr

from app.utils.schichtpaarung import LOKALE_ZEITZONE
from app.services.planung_arbeitstage import HINDERNIS_FEIERTAG, hindernis

ERLAUBTE_FREQ = ("DAILY", "WEEKLY", "MONTHLY")
FEIERTAGS_REGELN = ("auslassen", "verschieben", "ignorieren")
# lowest/highest absolute value; None = no upper limit
WERTEBEREICHE = {"INTERVAL": (1, None), "BYMONTH": (1, 12), "BYMONTHDAY": (1, 31)}
# one run creates at most a year of occurrences
DECKEL = 366
# bounds the rule walk when the series started long before 'ab'
ITERATIONS_DECKEL = 50000
# occurrences after 'bis' are only read to know which slots the series uses itself
BELEGUNG_VORLAUF = timedelta(days=31)
WOCHENTAG_KURZEL = ("mo", "di", "mi", "do", "fr", "sa", "so")
STANDARD_ARBEITSTAGE = WOCHENTAG_KURZEL[:5]
TAGE_KURZ = {"MO": "Mo", "TU": "Di", "WE": "Mi", "TH": "Do", "FR": "Fr", "SA": "Sa", "SU": "So"}
ORDINAL = {"1": "1.", "2": "2.", "3": "3.", "4": "4.", "-1": "letzten"}
# rrulestr needs a dtstart; the caller replaces it with the real first start
_START_PLATZHALTER = datetime(2000, 1, 1)


class SerienRegelUngueltig(ValueError):
    """The RRULE is not a usable series rule (answered as 422)."""


@dataclass(frozen=True)
class Serientermin:
    serie_start: datetime
    # actual start (later than serie_start when a holiday moved the day)
    start: datetime
    ende: datetime
    feiertag: bool
    verschoben: bool
    # skipped by the holiday rule or because the day is not a working day
    ausgelassen: bool
    # sonntag | samstag | feiertag | arbeitstag - why the day is skipped
    hindernis: Optional[str] = None

    @property
    def wird_angelegt(self) -> bool:
        return not self.ausgelassen


def parse_regel(regel: str) -> rrule:
    """RRULE without DTSTART; FREQ limited to daily, weekly and monthly."""
    text = (regel or "").strip().upper()
    if not text.startswith("FREQ="):
        raise SerienRegelUngueltig('Regel als RRULE angeben, z. B. "FREQ=WEEKLY;BYDAY=MO,TU"')
    if text[5:].split(";", 1)[0] not in ERLAUBTE_FREQ:
        raise SerienRegelUngueltig("Nur FREQ=DAILY, WEEKLY oder MONTHLY sind erlaubt")
    if "UNTIL=" in text:
        raise SerienRegelUngueltig("UNTIL wird nicht unterstützt – das Serienende über „bis“ steuern")
    _pruefe_werte(text)
    try:
        staffel = rrulestr(text, dtstart=_START_PLATZHALTER, ignoretz=True)
    except (ValueError, TypeError) as e:
        raise SerienRegelUngueltig(f"Regel ist nicht lesbar: {e}") from e
    if not isinstance(staffel, rrule):
        raise SerienRegelUngueltig("Genau eine RRULE angeben")
    return staffel


def _pruefe_werte(regel: str) -> None:
    # dateutil accepts these without complaint and then yields nothing at all
    for teil in regel.split(";")[1:]:
        name, _, wert = teil.partition("=")
        bereich = WERTEBEREICHE.get(name)
        if bereich is None:
            continue
        try:
            zahlen = [int(einzelwert) for einzelwert in wert.split(",")]
        except ValueError:
            continue  # dateutil reports the unreadable value itself
        unter, ober = bereich
        for zahl in zahlen:
            if zahl == 0 or abs(zahl) < unter or (ober is not None and abs(zahl) > ober):
                raise SerienRegelUngueltig(f"{name}={wert} ist kein gültiger Wert")


def termine_der_serie(
    regel: str,
    start: datetime,
    dauer_minuten: int,
    *,
    bis: date,
    feiertags_regel: str,
    feiertage: Mapping[date, str],
    arbeitstage: Sequence[str] = STANDARD_ARBEITSTAGE,
    ab: Optional[date] = None,
    include_saturdays: bool = False,
    include_sundays: bool = False,
    include_holidays: bool = False,
) -> List[Serientermin]:
    """Occurrences from 'ab' (default: series start) up to and including 'bis'.

    Sundays, holidays and days outside the working-time model are skipped by
    default; include_* lifts that per day type, feiertags_regel moves or
    includes holidays.
    """
    if feiertags_regel not in FEIERTAGS_REGELN:
        raise SerienRegelUngueltig("Unbekannte Feiertagsregel")
    wanduhr_start = start.astimezone(LOKALE_ZEITZONE).replace(tzinfo=None)
    staffel = parse_regel(regel).replace(dtstart=wanduhr_start)
    wanduhr_ende = datetime.combine(bis, time.max)
    dauer = timedelta(minutes=dauer_minuten)

    rohtermine = _rohtermine(staffel, wanduhr_ende + BELEGUNG_VORLAUF, ab, bis)
    belegt = set(rohtermine)
    versetzt: Set[datetime] = set()
    termine: List[Serientermin] = []
    inkl_feiertag = include_holidays or feiertags_regel == "ignorieren"

    for wanduhr in rohtermine:
        if wanduhr > wanduhr_ende:
            break
        serie_start = _lokal(wanduhr)
        tag = wanduhr.date()
        ist_feiertag = tag in feiertage

        if ist_feiertag and not inkl_feiertag:
            if feiertags_regel == "verschieben":
                verschoben = _naechster_freier_tag(
                    wanduhr, arbeitstage, feiertage, belegt | versetzt,
                    include_saturdays=include_saturdays,
                    include_sundays=include_sundays,
                )
                if verschoben is not None:
                    versetzt.add(verschoben)
                    start_neu = _lokal(verschoben)
                    termine.append(Serientermin(
                        serie_start, start_neu, start_neu + dauer,
                        False, verschoben=True, ausgelassen=False,
                    ))
                    continue
            termine.append(Serientermin(
                serie_start, serie_start, serie_start + dauer,
                True, verschoben=False, ausgelassen=True,
                hindernis=HINDERNIS_FEIERTAG,
            ))
            continue

        # a holiday explicitly included is planned regardless of weekday
        grund = None if ist_feiertag else hindernis(
            tag,
            arbeitstage=arbeitstage,
            feiertage={},
            include_saturdays=include_saturdays,
            include_sundays=include_sundays,
        )
        if grund is not None:
            termine.append(Serientermin(
                serie_start, serie_start, serie_start + dauer,
                False, verschoben=False, ausgelassen=True, hindernis=grund,
            ))
            continue

        termine.append(Serientermin(
            serie_start, serie_start, serie_start + dauer,
            ist_feiertag, verschoben=False, ausgelassen=False,
        ))
    return termine


def _rohtermine(
    staffel: rrule, wanduhr_ende: datetime, ab: Optional[date], zaehl_bis: date,
) -> List[datetime]:
    """Raw occurrences from ab up to wanduhr_ende; more than DECKEL of them up
    to zaehl_bis is a series the planner has to narrow down."""
    rohtermine: List[datetime] = []
    im_fenster = 0
    for iteriert, wanduhr in enumerate(staffel, start=1):
        if wanduhr > wanduhr_ende:
            break
        if ab is None or wanduhr.date() >= ab:
            rohtermine.append(wanduhr)
            if wanduhr.date() <= zaehl_bis:
                im_fenster += 1
            if im_fenster > DECKEL:
                raise SerienRegelUngueltig(
                    f"Die Serie erzeugt mehr als {DECKEL} Termine im Zeitraum – Zeitraum verkürzen"
                )
        if iteriert >= ITERATIONS_DECKEL:
            raise SerienRegelUngueltig("Serienstart liegt zu weit vor „ab“ – Zeitraum verkürzen")
    return rohtermine


def _naechster_freier_tag(
    wanduhr: datetime,
    arbeitstage: Sequence[str],
    feiertage: Mapping[date, str],
    belegt: Set[datetime],
    *,
    include_saturdays: bool = False,
    include_sundays: bool = False,
) -> Optional[datetime]:
    """Next allowed day at the same wall-clock time that is no holiday and
    not already used by the series (a daily series would otherwise double up)."""
    kandidat = wanduhr + timedelta(days=1)
    for _ in range(31):
        if (
            kandidat not in belegt
            and hindernis(
                kandidat.date(),
                arbeitstage=arbeitstage,
                feiertage=feiertage,
                include_saturdays=include_saturdays,
                include_sundays=include_sundays,
            ) is None
        ):
            return kandidat
        kandidat += timedelta(days=1)
    return None


def _lokal(wanduhr: datetime) -> datetime:
    return wanduhr.replace(tzinfo=LOKALE_ZEITZONE)


def regel_text(regel: str) -> str:
    """Short German description of a rule, for lists and confirmations."""
    teile = dict(p.split("=", 1) for p in regel.strip().upper().split(";") if "=" in p)
    try:
        interval = int(teile.get("INTERVAL", "1"))
    except ValueError:
        interval = 1
    freq = teile.get("FREQ", "")
    if freq == "DAILY":
        text = "Jeden Tag" if interval == 1 else f"Alle {interval} Tage"
    elif freq == "WEEKLY":
        text = ("Jede Woche" if interval == 1 else f"Alle {interval} Wochen") + _an_tagen(teile)
    elif freq == "MONTHLY":
        text = ("Jeden Monat" if interval == 1 else f"Alle {interval} Monate") + _im_monat(teile)
    else:
        return regel
    if teile.get("COUNT"):
        text += f", {teile['COUNT']} Termine"
    return text


def _an_tagen(teile: Mapping[str, str]) -> str:
    tage = [TAGE_KURZ.get(t, t) for t in teile.get("BYDAY", "").split(",") if t]
    return f" am {', '.join(tage)}" if tage else ""


def _im_monat(teile: Mapping[str, str]) -> str:
    if "BYMONTHDAY" in teile:
        if teile["BYMONTHDAY"] == "-1":
            return " am letzten Tag des Monats"
        return f" am {teile['BYMONTHDAY']}."
    if "BYDAY" in teile:
        tag = teile["BYDAY"]
        return f" am {ORDINAL.get(tag[:-2], '')} {TAGE_KURZ.get(tag[-2:], '')}".replace("  ", " ")
    return ""
