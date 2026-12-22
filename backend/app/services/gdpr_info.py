"""
TimeStamps Backend - GDPR Info Service (Art. 13/15 DSGVO)

Statische Informationsbausteine: Aufbewahrungsfristen, Rechtsgrundlagen,
Datenverwendungs-Uebersicht. Aus gdpr_export.py extrahiert.
"""
from typing import Dict
from datetime import datetime, timezone

from app.models.gdpr_schemas import GDPRDataUsageInfo


# =========================================================================
# GDPR INFO HELPERS
# =========================================================================

def get_retention_info() -> Dict[str, str]:
    """Aufbewahrungsfristen gemäß DSGVO und HGB"""
    return {
        "zeiterfassung": "10 Jahre (HGB §257 - Buchhaltungsrelevant)",
        "antraege": "10 Jahre (HGB §257 - Buchhaltungsrelevant)",
        "arbeitszeitkonto": "10 Jahre (HGB §257 - Buchhaltungsrelevant)",
        "urlaubskonto": "10 Jahre (HGB §257 - Buchhaltungsrelevant)",
        "konto_bewegungen": "10 Jahre (HGB §257 / GoBD)",
        "stammdaten": "Bis Beendigung des Arbeitsverhältnisses + 10 Jahre",
        "audit_log": "3 Jahre (DSGVO Rechenschaftspflicht)",
        "gps_daten": "10 Jahre (Auto-Delete nach Ablauf)",
    }

def get_legal_basis() -> Dict[str, str]:
    """Rechtsgrundlage für Datenverarbeitung (DSGVO Art. 6)"""
    return {
        "zeiterfassung": "Art. 6 Abs. 1 lit. b DSGVO (Vertragserfüllung)",
        "antraege": "Art. 6 Abs. 1 lit. b DSGVO (Vertragserfüllung)",
        "stammdaten": "Art. 6 Abs. 1 lit. b DSGVO (Vertragserfüllung)",
        "arbeitszeitkonto": "Art. 6 Abs. 1 lit. b DSGVO (Vertragserfüllung) + Art. 6 Abs. 1 lit. c DSGVO (Rechtliche Verpflichtung - ArbZG)",
        "urlaubskonto": "Art. 6 Abs. 1 lit. b DSGVO (Vertragserfüllung) + Art. 6 Abs. 1 lit. c DSGVO (Rechtliche Verpflichtung - BUrlG)",
        "konto_bewegungen": "Art. 6 Abs. 1 lit. b DSGVO (Vertragserfüllung) + Art. 6 Abs. 1 lit. c DSGVO (Rechtliche Verpflichtung - HGB §257/GoBD)",
        "gps_daten": "Art. 6 Abs. 1 lit. a DSGVO (Einwilligung)",
        "audit_log": "Art. 6 Abs. 1 lit. f DSGVO (Berechtigtes Interesse - Sicherheit)",
    }

# =========================================================================
# DATA USAGE INFO (Art. 13/14 DSGVO)
# =========================================================================

def get_data_usage_info() -> GDPRDataUsageInfo:
    """
    Informiert User über gespeicherte Daten (DSGVO Art. 13/14)
    """
    return GDPRDataUsageInfo(
        categories=[
            {
                "name": "Stammdaten",
                "data": "Name, Email, Telefon, Personalnummer, Rolle",
                "purpose": "Verwaltung des Arbeitsverhältnisses",
                "legal_basis": "Art. 6 Abs. 1 lit. b DSGVO (Vertragserfüllung)",
            },
            {
                "name": "Zeiterfassung",
                "data": "Arbeitszeiteinträge (Kommen/Gehen/Pausen)",
                "purpose": "Arbeitszeiterfassung gemäß ArbZG",
                "legal_basis": "Art. 6 Abs. 1 lit. c DSGVO (Rechtliche Verpflichtung)",
            },
            {
                "name": "GPS-Daten",
                "data": "Standortdaten bei Clock-In (optional)",
                "purpose": "Nachweis der Anwesenheit am Arbeitsort",
                "legal_basis": "Art. 6 Abs. 1 lit. a DSGVO (Einwilligung)",
            },
            {
                "name": "Anträge",
                "data": "Urlaubs- und Krankheitsanträge",
                "purpose": "Urlaubsverwaltung und Lohnabrechnung",
                "legal_basis": "Art. 6 Abs. 1 lit. b DSGVO (Vertragserfüllung)",
            },
            {
                "name": "Urlaubskonto & Kontobewegungen",
                "data": "Jahresansprüche, Resturlaubsüberträge, Verfallsdaten sowie Überstunden- und Urlaubskonto-Buchungen",
                "purpose": "Urlaubs- und Arbeitszeitkontenführung gemäß BUrlG und HGB §257",
                "legal_basis": "Art. 6 Abs. 1 lit. b und lit. c DSGVO",
            },
            {
                "name": "Audit-Log",
                "data": "Protokollierung von Systemzugriffen",
                "purpose": "IT-Sicherheit und Missbrauchsprävention",
                "legal_basis": "Art. 6 Abs. 1 lit. f DSGVO (Berechtigtes Interesse)",
            },
        ],
        retention_periods=get_retention_info(),
        recipients=[
            "Arbeitgeber (Geschäftsführung)",
            "Personalverwaltung",
            "Lohnbuchhaltung (extern)",
            "IT-Administration",
            "Keine Weitergabe an Dritte außer rechtlicher Verpflichtung",
        ],
        rights=[
            "Recht auf Auskunft (Art. 15 DSGVO)",
            "Recht auf Berichtigung (Art. 16 DSGVO)",
            "Recht auf Löschung (Art. 17 DSGVO) - Eingeschränkt durch HGB §257",
            "Recht auf Einschränkung der Verarbeitung (Art. 18 DSGVO)",
            "Recht auf Datenübertragbarkeit (Art. 20 DSGVO)",
            "Widerspruchsrecht (Art. 21 DSGVO)",
            "Beschwerderecht bei Aufsichtsbehörde (Art. 77 DSGVO)",
        ],
        contact={
            "name": "Datenschutzbeauftragter",
            "email": "privacy@example.com",
            "phone": "+49 XXX XXXXXXX",
            "address": "Musterstraße 1, 12345 Musterstadt",
        },
        last_updated=datetime.now(timezone.utc),
    )
