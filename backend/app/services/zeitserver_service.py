"""
TimeStamps Backend - Oeffentlicher Zeitserver-Abgleich & Serverzeit-Auswertung.

Zweck:
- Stellt fuer UI und Admin-Diagnose eine verlaessliche Serverzeit inkl. lokaler
  Zeitzone, Wochentag und Sommer-/Winterzeit-Kennzeichnung (MESZ/MEZ) bereit.
- Ermoeglicht den konfigurierbaren Abgleich gegen oeffentliche NTP-Zeitserver
  (Standard: PTB Braunschweig `ptbtime1.ptb.de`, `ptbtime2.ptb.de`, `de.pool.ntp.org`)
  per reinem Python-SNTP (UDP/123, ohne externe Abhaengigkeit).
- Sicherheit / GoBD:
  * SSRF-Schutz: Akzeptiert ausschliesslich validierte Domain-Hostnamen (keine
    IP-Literale, keine Schemas/Ports, keine internen `.local`/Single-Label-Hosts).
  * Verfuegbarkeit: Kurzer Timeout (1.2 s) + In-Memory-Cache (300 s TTL); ein
    nicht erreichbarer NTP-Server blockiert niemals das Stempeln oder die UI.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import ipaddress
import re
import socket
import struct
import time
from typing import Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from app.utils.schichtpaarung import resolve_zeitzone

NTP_EPOCH_DELTA = 2208988800  # Sekunden zwischen 1900-01-01 und 1970-01-01
DEFAULT_ZEITQUELLE_MODUS = "system_ntp"
DEFAULT_ZEITSERVER_HOSTS: Tuple[str, ...] = (
    "ptbtime1.ptb.de",
    "ptbtime2.ptb.de",
    "de.pool.ntp.org",
)
VALID_ZEITQUELLE_MODI = ("system_ntp", "ntp_abgleich")

_HOSTNAME_RE = re.compile(
    r"^(?=.{3,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$"
)
_BLOCKED_SUFFIXES = (".local", ".internal", ".localhost", ".lan", ".home", ".arpa")

_WOCHENTAGE_DE = (
    "Montag",
    "Dienstag",
    "Mittwoch",
    "Donnerstag",
    "Freitag",
    "Samstag",
    "Sonntag",
)

_CACHE_TTL_SEC = 300.0
_NTP_CACHE: Dict[Tuple[str, ...], Tuple[float, "NtpAbgleichErgebnis"]] = {}


@dataclass(frozen=True)
class NtpAbgleichErgebnis:
    """Ergebnis eines SNTP-Abgleichs gegen oeffentliche Zeitserver."""

    erreichbar: bool
    abgleich_quelle: Optional[str]
    drift_ms: Optional[int]
    ntp_utc: Optional[datetime]
    fehler: Optional[str] = None
    geprueft_am: Optional[datetime] = None


def parse_zeitserver_hosts(raw: Optional[str]) -> List[str]:
    """Zerlegt und bereinigt eine kommagetrennte Liste oeffentlicher NTP-Hostnamen."""
    if not raw:
        return list(DEFAULT_ZEITSERVER_HOSTS)
    hosts: List[str] = []
    for part in raw.split(","):
        cleaned = part.strip().lower().rstrip(".")
        if not cleaned or cleaned in hosts:
            continue
        hosts.append(cleaned)
    return hosts


def _is_public_ip(ip_str: str) -> bool:
    """True nur fuer global routbare oeffentliche IP-Adressen (kein Loopback/Privat/Link-Local)."""
    ip = ipaddress.ip_address(ip_str.split("%", 1)[0])
    return (
        ip.is_global
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_multicast
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def _resolve_public_ntp_targets(host: str) -> List[Tuple[int, str]]:
    """Loest Hostnamen per DNS auf und lehnt jede nicht-oeffentliche Ziel-IP ab."""
    infos = socket.getaddrinfo(host, 123, type=socket.SOCK_DGRAM)
    ipv4_targets: List[Tuple[int, str]] = []
    ipv6_targets: List[Tuple[int, str]] = []
    seen: set[Tuple[int, str]] = set()
    for family, _, _, _, sockaddr in infos:
        if family not in (socket.AF_INET, socket.AF_INET6) or not sockaddr:
            continue
        ip_raw = str(sockaddr[0]).split("%", 1)[0]
        if not _is_public_ip(ip_raw):
            raise ValueError(
                f"Zeitserver-Hostname '{host}' löst auf eine nicht-öffentliche Adresse auf: {ip_raw}"
            )
        target = (family, ip_raw)
        if target in seen:
            continue
        seen.add(target)
        if family == socket.AF_INET:
            ipv4_targets.append(target)
        else:
            ipv6_targets.append(target)
    targets = ipv4_targets + ipv6_targets
    if not targets:
        raise ValueError(f"Zeitserver-Hostname '{host}' lieferte keine gültige Zieladresse.")
    return targets


def validate_zeitserver_hosts(raw: Optional[str]) -> str:
    """Validiert NTP-Hostnamen gegen SSRF/Fehleingaben (inkl. DNS-Pruefung) und normalisiert als CSV."""
    hosts = parse_zeitserver_hosts(raw)
    if not hosts:
        raise ValueError("Mindestens ein gültiger öffentlicher Zeitserver-Hostname erforderlich.")
    if len(hosts) > 6:
        raise ValueError("Maximal 6 Zeitserver-Hostnamen sind zulässig.")
    for host in hosts:
        if any(host.endswith(suffix) for suffix in _BLOCKED_SUFFIXES):
            raise ValueError(f"Lokaler oder reservierter Hostname nicht zulässig: {host}")
        if not _HOSTNAME_RE.match(host):
            raise ValueError(
                f"Ungültiger Zeitserver-Hostname '{host}'. Erwartet z. B. ptbtime1.ptb.de"
            )
        try:
            _resolve_public_ntp_targets(host)
        except socket.gaierror:
            # Ohne DNS-Netz (z. B. isolierte Tests) erst beim konkreten Sendeversuch aufloesen.
            pass
    return ", ".join(hosts)


def _sntp_query_sync(host: str, timeout_sec: float = 1.2) -> Tuple[datetime, int]:
    """Fragt einen NTP-Server synchron per SNTP v3 (UDP/123) ab -> (utc_dt, drift_ms)."""
    targets = _resolve_public_ntp_targets(host)
    family, target_ip = targets[0]
    target_norm = ipaddress.ip_address(target_ip)

    pkt = bytearray(48)
    pkt[0] = 0x1B  # LI=0, VN=3, Mode=3 (client)

    with socket.socket(family, socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout_sec)
        t1 = time.time()
        tx_sec_expected = int(t1) + NTP_EPOCH_DELTA
        tx_frac_expected = int((t1 - int(t1)) * 2**32) & 0xFFFFFFFF
        struct.pack_into("!2I", pkt, 40, tx_sec_expected, tx_frac_expected)
        sock.sendto(pkt, (target_ip, 123))
        data, peer_addr = sock.recvfrom(1024)
        t4 = time.time()

    if not peer_addr or len(peer_addr) < 2:
        raise ValueError("SNTP-Antwort ohne Absenderadresse")
    peer_ip = str(peer_addr[0]).split("%", 1)[0]
    if ipaddress.ip_address(peer_ip) != target_norm or int(peer_addr[1]) != 123:
        raise ValueError(f"SNTP-Antwort kam von unerwartetem Absender {peer_addr[0]}:{peer_addr[1]}")

    if len(data) < 48:
        raise ValueError(f"Ungültige SNTP-Antwort ({len(data)} Bytes)")

    first_byte = data[0]
    stratum = data[1]
    li = (first_byte >> 6) & 0x03
    mode = first_byte & 0x07
    if mode != 4:
        raise ValueError(f"Ungültiger SNTP-Modus ({mode}, erwartet Server-Mode 4)")
    if stratum == 0:
        raise ValueError("SNTP Kiss-o'-Death / Stratum 0 abgelehnt")
    if li == 3:
        raise ValueError("SNTP-Server nicht synchronisiert (Leap Indicator 3)")
    if stratum > 15:
        raise ValueError(f"SNTP-Server nicht synchronisiert (Stratum {stratum})")

    unpacked = struct.unpack("!12I", data[:48])
    if (unpacked[6], unpacked[7]) != (tx_sec_expected, tx_frac_expected):
        raise ValueError("SNTP-Originate-Timestamp stimmt nicht mit Anfrage überein")
    if unpacked[10] == 0 and unpacked[11] == 0:
        raise ValueError("SNTP-Antwort enthält keinen Transmit-Timestamp")

    recv_sec = unpacked[8] - NTP_EPOCH_DELTA
    recv_frac = unpacked[9] / 2**32
    tx_sec = unpacked[10] - NTP_EPOCH_DELTA
    tx_frac = unpacked[11] / 2**32

    t2 = recv_sec + recv_frac
    t3 = tx_sec + tx_frac
    offset_sec = ((t2 - t1) + (t3 - t4)) / 2.0
    ntp_unix = t4 + offset_sec
    drift_ms = int(round(offset_sec * 1000.0))
    return datetime.fromtimestamp(ntp_unix, tz=timezone.utc), drift_ms


def pruefe_zeitserver_sync(
    hosts: Optional[List[str]] = None,
    *,
    timeout_sec: float = 1.2,
    use_cache: bool = True,
) -> NtpAbgleichErgebnis:
    """Prueft konfigurierte NTP-Server der Reihe nach und liefert das erste Ergebnis."""
    host_list = tuple(hosts or DEFAULT_ZEITSERVER_HOSTS)
    now_mono = time.monotonic()

    if use_cache and host_list in _NTP_CACHE:
        cached_at, cached_res = _NTP_CACHE[host_list]
        if (now_mono - cached_at) < _CACHE_TTL_SEC:
            return cached_res

    letzter_fehler: Optional[str] = None
    for host in host_list:
        try:
            ntp_dt, drift_ms = _sntp_query_sync(host, timeout_sec=timeout_sec)
            ergebnis = NtpAbgleichErgebnis(
                erreichbar=True,
                abgleich_quelle=host,
                drift_ms=drift_ms,
                ntp_utc=ntp_dt,
                fehler=None,
                geprueft_am=datetime.now(timezone.utc),
            )
            _NTP_CACHE[host_list] = (now_mono, ergebnis)
            return ergebnis
        except Exception as exc:
            letzter_fehler = f"{host}: {exc}"

    ergebnis = NtpAbgleichErgebnis(
        erreichbar=False,
        abgleich_quelle=None,
        drift_ms=None,
        ntp_utc=None,
        fehler=letzter_fehler or "Kein Zeitserver erreichbar",
        geprueft_am=datetime.now(timezone.utc),
    )
    if use_cache:
        _NTP_CACHE[host_list] = (now_mono, ergebnis)
    return ergebnis


def clear_ntp_cache() -> None:
    """Leert den In-Memory-NTP-Cache (z. B. nach Settings-Update oder in Tests)."""
    _NTP_CACHE.clear()


def _hat_sommerzeit_im_jahr(tz: ZoneInfo, jahr: int) -> bool:
    """Prueft per Jan/Jul-Stichprobe, ob die Zeitzone im Jahr eine Sommerzeit-Umstellung kennt."""
    jan = datetime(jahr, 1, 15, 12, 0, tzinfo=tz)
    jul = datetime(jahr, 7, 15, 12, 0, tzinfo=tz)
    if jan.utcoffset() != jul.utcoffset():
        return True
    return any(bool(dt.dst() and dt.dst().total_seconds() > 0) for dt in (jan, jul))


def _zeitzonen_kuerzel(lokal: datetime, tz: ZoneInfo) -> Tuple[bool, str, str, int]:
    """Ermittelt DST-Status, Kuerzel (MEZ/MESZ o. IANA-Abbr) und Label."""
    dst_delta = lokal.dst()
    sommerzeit = bool(dst_delta and dst_delta.total_seconds() > 0)
    hat_dst = sommerzeit or _hat_sommerzeit_im_jahr(tz, lokal.year)
    offset_delta = lokal.utcoffset() or timedelta(0)
    offset_min = int(round(offset_delta.total_seconds() / 60))
    sign = "+" if offset_min >= 0 else "-"
    abs_min = abs(offset_min)
    hrs, mins = divmod(abs_min, 60)
    utc_str = f"UTC{sign}{hrs}" if mins == 0 else f"UTC{sign}{hrs}:{mins:02d}"

    raw_abbr = lokal.tzname() or ""
    if tz.key == "Europe/Berlin" or raw_abbr in ("CET", "CEST"):
        kuerzel = "MESZ" if sommerzeit else "MEZ"
    else:
        kuerzel = raw_abbr or utc_str

    if not hat_dst:
        jahreszeit = "Keine Umstellung"
    else:
        jahreszeit = "Sommerzeit" if sommerzeit else "Winterzeit"
    label = f"{jahreszeit} ({kuerzel}, {utc_str})"
    return sommerzeit, kuerzel, label, offset_min


def baue_serverzeit_payload(
    *,
    zeitzone: Optional[str] = None,
    zeitquelle_modus: str = DEFAULT_ZEITQUELLE_MODUS,
    zeitserver_hosts: Optional[str] = None,
    now_utc: Optional[datetime] = None,
    mit_ntp_abgleich: bool = False,
) -> dict:
    """Erstellt die strukturierte Serverzeit-Antwort inkl. Wochentag und DST."""
    hosts = parse_zeitserver_hosts(zeitserver_hosts)
    hosts_csv = ", ".join(hosts)

    abgleich: Optional[NtpAbgleichErgebnis] = None
    if zeitquelle_modus == "ntp_abgleich" or mit_ntp_abgleich:
        abgleich = pruefe_zeitserver_sync(hosts, use_cache=not mit_ntp_abgleich)

    # Zeitstempel erst nach dem (ggf. mehrsekündigen) NTP-Abgleich lesen (#48)
    utc_now = now_utc or datetime.now(timezone.utc)
    if utc_now.tzinfo is None:
        utc_now = utc_now.replace(tzinfo=timezone.utc)
    else:
        utc_now = utc_now.astimezone(timezone.utc)

    if (
        zeitquelle_modus == "ntp_abgleich"
        and abgleich is not None
        and abgleich.erreichbar
        and abgleich.drift_ms is not None
    ):
        utc_now = utc_now + timedelta(milliseconds=abgleich.drift_ms)

    tz = resolve_zeitzone(zeitzone, fallback_on_invalid=True)
    lokal = utc_now.astimezone(tz)
    sommerzeit, kuerzel, label, offset_min = _zeitzonen_kuerzel(lokal, tz)
    wochentag = _WOCHENTAGE_DE[lokal.weekday()]

    return {
        "server_utc": utc_now,
        "zeitzone": tz.key,
        "lokale_zeit": lokal,
        "wochentag": wochentag,
        "sommerzeit": sommerzeit,
        "zeitzonen_kuerzel": kuerzel,
        "jahreszeit_label": label,
        "utc_offset_minuten": offset_min,
        "zeitquelle_modus": zeitquelle_modus if zeitquelle_modus in VALID_ZEITQUELLE_MODI else DEFAULT_ZEITQUELLE_MODUS,
        "zeitserver": hosts_csv,
        "abgleich_ok": abgleich.erreichbar if abgleich is not None else None,
        "abgleich_quelle": abgleich.abgleich_quelle if abgleich is not None else None,
        "abgleich_drift_ms": abgleich.drift_ms if abgleich is not None else None,
        "abgleich_fehler": abgleich.fehler if abgleich is not None else None,
    }
