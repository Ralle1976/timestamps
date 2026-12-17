"""Unit-Tests fuer zeitserver_service, /settings/zeitquelle & /zeiterfassung/server-zeit."""
from datetime import datetime, timedelta, timezone
import socket
import struct
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from starlette.requests import Request

import app.routers.settings_arbzg as settings_arbzg_mod
import app.routers.zeiterfassung_secure as ze_secure_mod
import app.services.zeitserver_service as zeitserver_mod
from app.schemas.settings import ZeitquelleSettingsPutRequest, ZeitquelleTestRequest


def _req(path: str = "/api/v1/settings/zeitquelle", method: str = "GET") -> Request:
    return Request({
        "type": "http",
        "method": method,
        "path": path,
        "headers": [(b"user-agent", b"pytest-zeitquelle")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    })


def test_validate_zeitserver_hosts_blockt_ssrf_und_erlaubt_ptb():
    assert (
        zeitserver_mod.validate_zeitserver_hosts(" PTBTime1.ptb.de , de.pool.ntp.org , ptbtime1.ptb.de ")
        == "ptbtime1.ptb.de, de.pool.ntp.org"
    )
    for bad in ("127.0.0.1", "localhost", "169.254.169.254", "http://ptbtime1.ptb.de", "intranet.local"):
        with pytest.raises(ValueError):
            zeitserver_mod.validate_zeitserver_hosts(bad)


def test_baue_serverzeit_payload_unterscheidet_winter_und_sommerzeit():
    winter = zeitserver_mod.baue_serverzeit_payload(
        zeitzone="Europe/Berlin",
        now_utc=datetime(2026, 12, 16, 14, 15, tzinfo=timezone.utc),
    )
    assert winter["wochentag"] == "Mittwoch"
    assert winter["sommerzeit"] is False
    assert winter["zeitzonen_kuerzel"] == "MEZ"
    assert winter["jahreszeit_label"] == "Winterzeit (MEZ, UTC+1)"
    assert winter["utc_offset_minuten"] == 60

    sommer = zeitserver_mod.baue_serverzeit_payload(
        zeitzone="Europe/Berlin",
        now_utc=datetime(2026, 7, 15, 13, 15, tzinfo=timezone.utc),
    )
    assert sommer["wochentag"] == "Mittwoch"
    assert sommer["sommerzeit"] is True
    assert sommer["zeitzonen_kuerzel"] == "MESZ"
    assert sommer["jahreszeit_label"] == "Sommerzeit (MESZ, UTC+2)"
    assert sommer["utc_offset_minuten"] == 120


def test_pruefe_zeitserver_sync_mit_fallback_auf_zweiten_server(monkeypatch):
    zeitserver_mod.clear_ntp_cache()

    def _fake_query(host: str, timeout_sec: float = 1.2):
        if host == "ptbtime1.ptb.de":
            raise TimeoutError("timed out")
        return datetime(2026, 12, 16, 14, 20, tzinfo=timezone.utc), 4

    monkeypatch.setattr(zeitserver_mod, "_sntp_query_sync", _fake_query)
    erg = zeitserver_mod.pruefe_zeitserver_sync(
        ["ptbtime1.ptb.de", "de.pool.ntp.org"], use_cache=False
    )
    assert erg.erreichbar is True
    assert erg.abgleich_quelle == "de.pool.ntp.org"
    assert erg.drift_ms == 4


@pytest.mark.asyncio
async def test_settings_zeitquelle_lesen_speichern_und_testen(monkeypatch):
    tenant_id = uuid4()
    admin_id = uuid4()
    payload = SimpleNamespace(user_id=admin_id, tenant_id=tenant_id)
    row = SimpleNamespace(
        zeitquelle_modus="system_ntp",
        zeitserver_hosts="ptbtime1.ptb.de, de.pool.ntp.org",
    )

    db = AsyncMock()
    db.execute = AsyncMock(
        return_value=SimpleNamespace(
            first=lambda: (row.zeitquelle_modus, row.zeitserver_hosts),
            scalar_one_or_none=lambda: row,
        )
    )
    audit = SimpleNamespace(log=AsyncMock())
    monkeypatch.setattr(settings_arbzg_mod, "AuditRepo", lambda _db: audit)

    gelesen = await settings_arbzg_mod.zeitquelle_lesen(
        _req(), current_user=payload, tenant_id=tenant_id, db=db
    )
    assert gelesen.zeitquelle_modus == "system_ntp"
    assert gelesen.hosts_liste == ["ptbtime1.ptb.de", "de.pool.ntp.org"]

    gespeichert = await settings_arbzg_mod.zeitquelle_speichern(
        _req(method="PUT"),
        ZeitquelleSettingsPutRequest(
            zeitquelle_modus="ntp_abgleich",
            zeitserver_hosts="ptbtime2.ptb.de, time.cloudflare.com",
        ),
        current_user=payload,
        tenant_id=tenant_id,
        db=db,
    )
    assert gespeichert.zeitquelle_modus == "ntp_abgleich"
    assert gespeichert.hosts_liste == ["ptbtime2.ptb.de", "time.cloudflare.com"]
    audit.log.assert_awaited_once()
    assert audit.log.call_args.kwargs["aktion"] == "zeitquelle_aktualisiert"
    db.commit.assert_awaited_once()

    monkeypatch.setattr(
        settings_arbzg_mod,
        "pruefe_zeitserver_sync",
        lambda hosts, use_cache=False: zeitserver_mod.NtpAbgleichErgebnis(
            erreichbar=True,
            abgleich_quelle=hosts[0],
            drift_ms=-3,
            ntp_utc=datetime(2026, 12, 16, 14, 25, tzinfo=timezone.utc),
        ),
    )
    probe = await settings_arbzg_mod.zeitquelle_testen(
        _req("/api/v1/settings/zeitquelle/test", "POST"),
        ZeitquelleTestRequest(zeitserver_hosts="ptbtime2.ptb.de"),
        current_user=payload,
        tenant_id=tenant_id,
        db=db,
    )
    assert probe.erreichbar is True
    assert probe.abgleich_quelle == "ptbtime2.ptb.de"
    assert probe.drift_ms == -3


@pytest.mark.asyncio
async def test_server_zeit_endpoint_liest_mandanten_zeitzone():
    tenant_id = uuid4()
    payload = SimpleNamespace(user_id=uuid4(), tenant_id=tenant_id)
    db = AsyncMock()
    db.execute = AsyncMock(
        return_value=SimpleNamespace(
            first=lambda: ("Europe/Berlin", "system_ntp", "ptbtime1.ptb.de")
        )
    )
    res = await ze_secure_mod.server_zeit_abrufen(
        _req("/api/v1/zeiterfassung/server-zeit"),
        current_user=payload,
        tenant_id=tenant_id,
        db=db,
    )
    assert res.zeitzone == "Europe/Berlin"
    assert res.zeitzonen_kuerzel in ("MEZ", "MESZ")
    assert res.zeitquelle_modus == "system_ntp"


def test_zeitzonen_ohne_sommerzeit_zeigen_keine_umstellung():
    for monat in (1, 7):
        dubai = zeitserver_mod.baue_serverzeit_payload(
            zeitzone="Asia/Dubai",
            now_utc=datetime(2026, monat, 15, 12, 0, tzinfo=timezone.utc),
        )
        assert dubai["sommerzeit"] is False
        assert dubai["jahreszeit_label"] == "Keine Umstellung (+04, UTC+4)"
        assert "Winterzeit" not in dubai["jahreszeit_label"]

    # Suedhalbkugel mit Sommerzeit behaelt Sommer-/Winterzeit
    auckland_dec = zeitserver_mod.baue_serverzeit_payload(
        zeitzone="Pacific/Auckland",
        now_utc=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
    )
    assert auckland_dec["sommerzeit"] is True
    assert auckland_dec["jahreszeit_label"].startswith("Sommerzeit ")


@pytest.mark.parametrize(
    "host, resolved_ip",
    [
        ("127.0.0.1.nip.io", "127.0.0.1"),
        ("10.0.0.1.nip.io", "10.0.0.1"),
        ("169.254.169.254.nip.io", "169.254.169.254"),
        ("localtest.me", "127.0.0.1"),
        ("ipv6-loopback.example.test", "::1"),
        ("cgnat.example.test", "100.64.0.1"),
    ],
)
def test_ssrf_schutz_loest_dns_auf_und_blockt_interne_ips(monkeypatch, host, resolved_ip):
    family = socket.AF_INET6 if ":" in resolved_ip else socket.AF_INET
    sockaddr = (resolved_ip, 123, 0, 0) if family == socket.AF_INET6 else (resolved_ip, 123)
    monkeypatch.setattr(
        zeitserver_mod.socket,
        "getaddrinfo",
        lambda h, p, type=0: [(family, socket.SOCK_DGRAM, 17, "", sockaddr)],
    )

    with pytest.raises(ValueError, match="nicht-öffentliche Adresse"):
        zeitserver_mod.validate_zeitserver_hosts(host)

    with pytest.raises(ValueError, match="nicht-öffentliche Adresse"):
        zeitserver_mod._sntp_query_sync(host)


def test_sntp_query_validiert_rfc4330_header_und_sendet_an_aufgeloeste_ip(monkeypatch):
    public_ip = "192.53.103.108"
    monkeypatch.setattr(
        zeitserver_mod.socket,
        "getaddrinfo",
        lambda h, p, type=0: [(socket.AF_INET, socket.SOCK_DGRAM, 17, "", (public_ip, 123))],
    )

    class FakeSocket:
        def __init__(self, reply_builder):
            self.reply_builder = reply_builder
            self.sent_to = None
            self.sent_pkt = None

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def settimeout(self, _t):
            pass

        def sendto(self, pkt, addr):
            self.sent_pkt = bytes(pkt)
            self.sent_to = addr

        def recvfrom(self, _buf):
            return self.reply_builder(self.sent_pkt)

    def _build_reply(sent_pkt, *, li=0, vn=3, mode=4, stratum=2, orig_override=None, peer=(public_ip, 123), tx_sec=None):
        pkt = bytearray(48)
        pkt[0] = ((li & 0x03) << 6) | ((vn & 0x07) << 3) | (mode & 0x07)
        pkt[1] = stratum
        orig_s, orig_f = struct.unpack("!2I", sent_pkt[40:48])
        if orig_override is not None:
            orig_s, orig_f = orig_override
        struct.pack_into("!2I", pkt, 24, orig_s, orig_f)
        now_ntp = (int(tx_sec if tx_sec is not None else 1_765_894_500) + zeitserver_mod.NTP_EPOCH_DELTA)
        struct.pack_into("!2I", pkt, 32, now_ntp, 0)
        struct.pack_into("!2I", pkt, 40, now_ntp, 0)
        return bytes(pkt), peer

    # 1) Gueltige Antwort -> akzeptiert und direkt an aufgeloeste IP gesendet
    good_sock = FakeSocket(lambda req: _build_reply(req))
    monkeypatch.setattr(zeitserver_mod.socket, "socket", lambda *a, **kw: good_sock)
    dt, _drift = zeitserver_mod._sntp_query_sync("ptbtime1.ptb.de")
    assert good_sock.sent_to == (public_ip, 123)
    assert dt.tzinfo == timezone.utc

    # 2) Ungueltige Antworten muessen abgelehnt werden (#49)
    bad_cases = [
        ("Kiss-o'-Death", lambda req: _build_reply(req, li=3, stratum=0)),
        ("Leap Indicator 3", lambda req: _build_reply(req, li=3, stratum=2)),
        ("Stratum 0", lambda req: _build_reply(req, li=0, stratum=0)),
        ("Stratum 16", lambda req: _build_reply(req, li=0, stratum=16)),
        ("erwartet Server-Mode 4", lambda req: _build_reply(req, mode=3, stratum=2)),
        ("Originate-Timestamp", lambda req: _build_reply(req, orig_override=(123, 456))),
        ("unerwartetem Absender", lambda req: _build_reply(req, peer=("198.51.100.99", 123))),
    ]
    for expected_msg, builder in bad_cases:
        bad_sock = FakeSocket(builder)
        monkeypatch.setattr(zeitserver_mod.socket, "socket", lambda *a, **kw: bad_sock)
        with pytest.raises(ValueError, match=expected_msg):
            zeitserver_mod._sntp_query_sync("ptbtime1.ptb.de")


def test_baue_serverzeit_payload_stempelt_nach_ntp_abgleich_und_wendet_drift_an(monkeypatch):
    zeitserver_mod.clear_ntp_cache()
    t0 = datetime(2026, 12, 16, 14, 0, 0, tzinfo=timezone.utc)
    clock = {"now": t0}

    class FakeDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock["now"] if tz is None else clock["now"].astimezone(tz)

    def _slow_sync(hosts, *, use_cache=True):
        # Simuliert 2 Sekunden NTP-Abfragezeit + -120 s gemessene Abweichung
        clock["now"] = clock["now"] + timedelta(seconds=2)
        return zeitserver_mod.NtpAbgleichErgebnis(
            erreichbar=True,
            abgleich_quelle=hosts[0],
            drift_ms=-120_000,
            ntp_utc=clock["now"] - timedelta(seconds=120),
        )

    monkeypatch.setattr(zeitserver_mod, "datetime", FakeDatetime)
    monkeypatch.setattr(zeitserver_mod, "pruefe_zeitserver_sync", _slow_sync)

    res = zeitserver_mod.baue_serverzeit_payload(
        zeitzone="Europe/Berlin",
        zeitquelle_modus="ntp_abgleich",
        zeitserver_hosts="ptbtime1.ptb.de",
    )
    # Systemuhr steht nach Abgleich bei 14:00:02; mit -120 s Drift -> 13:58:02
    assert res["server_utc"] == datetime(2026, 12, 16, 13, 58, 2, tzinfo=timezone.utc)
    assert res["abgleich_drift_ms"] == -120_000


@pytest.mark.asyncio
async def test_reiner_modus_wechsel_leert_ntp_cache(monkeypatch):
    """Regression #39: Wechsel system_ntp -> ntp_abgleich mit gleichen Hosts darf kein
    altes Abgleich-Ergebnis aus dem Cache liefern (z. B. aus einer frueheren
    ntp_abgleich-Phase oder dem manuellen Zeitserver-Test)."""
    tenant_id = uuid4()
    payload = SimpleNamespace(user_id=uuid4(), tenant_id=tenant_id)
    hosts = "ptbtime1.ptb.de, de.pool.ntp.org"
    row = SimpleNamespace(zeitquelle_modus="system_ntp", zeitserver_hosts=hosts)
    db = AsyncMock()
    db.execute = AsyncMock(
        return_value=SimpleNamespace(
            scalar_one_or_none=lambda: row,
            first=lambda: ("Europe/Berlin", row.zeitquelle_modus, row.zeitserver_hosts),
        )
    )
    monkeypatch.setattr(
        settings_arbzg_mod, "AuditRepo", lambda _db: SimpleNamespace(log=AsyncMock())
    )

    async def server_zeit_lesen():
        return await ze_secure_mod.server_zeit_abrufen(
            _req("/api/v1/zeiterfassung/server-zeit"),
            current_user=payload,
            tenant_id=tenant_id,
            db=db,
        )

    def _nicht_erreichbar(host: str, timeout_sec: float = 1.2):
        raise TimeoutError("alt")

    def _frisch(host: str, timeout_sec: float = 1.2):
        return datetime(2026, 12, 16, 14, 30, tzinfo=timezone.utc), 2

    zeitserver_mod.clear_ntp_cache()

    # 1. system_ntp: kein Abgleich
    assert (await server_zeit_lesen()).abgleich_ok is None

    # Altes Fehler-Ergebnis unter denselben Hosts ablegen, danach sind die Server wieder da
    monkeypatch.setattr(zeitserver_mod, "_sntp_query_sync", _nicht_erreichbar)
    zeitserver_mod.pruefe_zeitserver_sync(zeitserver_mod.parse_zeitserver_hosts(hosts))
    monkeypatch.setattr(zeitserver_mod, "_sntp_query_sync", _frisch)

    # 2. Reiner Modus-Wechsel, Hosts unveraendert
    await settings_arbzg_mod.zeitquelle_speichern(
        _req(method="PUT"),
        ZeitquelleSettingsPutRequest(zeitquelle_modus="ntp_abgleich", zeitserver_hosts=hosts),
        current_user=payload,
        tenant_id=tenant_id,
        db=db,
    )

    # 3. Sofort danach: frischer Abgleich statt Cache-Eintrag
    res = await server_zeit_lesen()
    assert res.zeitquelle_modus == "ntp_abgleich"
    assert res.abgleich_ok is True
    assert res.abgleich_quelle == "ptbtime1.ptb.de"
    assert res.abgleich_drift_ms == 2
    assert res.abgleich_fehler is None

    # Fake-Ergebnis nicht in andere Tests laufen lassen
    zeitserver_mod.clear_ntp_cache()
