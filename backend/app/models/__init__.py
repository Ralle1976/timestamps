"""
TimeStamps Backend - Models Package
Exports all SQLAlchemy models for the application
"""

# Import Base first
from app.db.database import Base

# Import models in dependency order to ensure proper relationship resolution
from app.models.tenant import Tenant, TenantSettings
from app.models.kolonne import Kolonne
from app.models.kolonne_mitglied import KolonneMitglied
from app.models.mitarbeiter import Mitarbeiter
from app.models.auftrag import Auftrag
from app.models.auftrag_standort import AuftragStandort
from app.models.auftrag_leistung import AuftragLeistung, AuftragsLeistung
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.antrag import Antrag
from app.models.audit_log import AuditLog
from app.models.audit_change_history import (
    AuditChangeHistory,
    RuleRiskAcknowledgementModel,
    TarifRateSliceModel,
)
from app.models.wave2a import (
    AutoPauseKonflikt,
    NachbearbeitungAntrag,
    WebPushSubscription,
)
from app.models.wave3a import (
    AuftragAkteEintrag,
    AuftragDokument,
    MonatsRetroDelta,
)
from app.models.gps_consent import GPSConsent
from app.models.arbeitstag import Arbeitstag
from app.models.arbeitszeitkonto import Arbeitszeitkonto
from app.models.arbeitszeitkalender import Arbeitszeitkalender, Feiertag
from app.models.schichtplan import (
    SchichtDefinition,
    SchichtZyklus,
    SchichtGruppe,
    SchichtZuordnung,
    SCHICHTARTEN,
    ZUORDNUNG_TYPEN,
)
from app.models.jugendschutz import (
    JugendschutzProfil, 
    JugendschutzRestriktion, 
    JugendschutzVerstoss,
    Altersgruppe,
    VerstossTyp,
    Schweregrad
)
from app.models.muschutz import (
    MutterschutzProfil,
    Beschaeftigungsverbot,
    Stillzeit,
    Gefaehrdungsbeurteilung,
    MutterschutzStatus,
    BeschaeftigungsverbotTyp
)
from app.models.export_models import (
    ExportJob,
    ExportTemplate,
    ExportProtokoll,
    ArchivierterExport
)
from app.models.qualifikation import Qualifikation, QualifikationSatz
from app.models.maschine import Maschine
from app.models.einsatz import Einsatz
from app.models.planungsansicht import PlanungsAnsicht
from app.models.monitor_geraet import MonitorGeraet
from app.models.saetze import (
    MitarbeiterStundensatz,
    Verrechnungssatz,
    Zuschlagssatz,
)
from app.models.vier_augen import VierAugenFreigabe
from app.models.export_batches import ExportBatch, ExportBatchItem, LohnartMapping
# MS 7: Pflicht-2FA (TOTP) & Zeitmodelle
from app.models.mfa import UserMfaTotp, UserMfaRecoveryCode
from app.models.passkey import UserPasskey
from app.models.zeitmodell import Zeitmodell, MitarbeiterZeitmodell
# MS 9: resources (employees, machines, extern) and the planner
from app.models.plan_qualifikation import PlanQualifikation
from app.models.ressource import Ressource
from app.models.ressource_details import (
    RessourceQualifikation,
    RessourceStundensatz,
    RessourceSperrzeit
)
from app.models.maschinen_zeit import MaschinenZeiteintrag
from app.models.planung_serie import PlanSerie
from app.models.planung_eintrag import PlanEintrag, PlanEintragRessource
from app.models.planung_einstellung import PlanEinstellung
# MS 14: Aussendienst Pro + Regieberichte
from app.models.aussendienst import AussendienstBuchung, VMA_TYPEN
from app.models.regiebericht import Regiebericht, REGIEBERICHT_STATUS
# MS 13: Branchen-Presets, Stundenzettel, Kiosk, Hinweise & Zertifikate
from app.models.stundenzettel import Stundenzettel, StundenzettelPos, STUNDENZETTEL_STATUS
from app.models.kiosk_zugang import KioskLoginSperre, KioskZugang
from app.models.hinweis import (
    HinweisQuittung,
    MitarbeiterZertifikat,
    ZERTIFIKAT_TYPEN,
)
# MS 12: DACH-Abwesenheitskatalog, Betriebsferien, Urlaubskonten & Monatsabschluesse
from app.models.abwesenheit import Abwesenheitsart, Betriebsferien
from app.models.urlaubskonto import Urlaubskonto
from app.models.monatsabschluss import Monatsabschluss
# MS 15: Arbeitsunfall-Dokumentation (SGB VII §193)
from app.models.arbeitsunfall import Arbeitsunfall, ARBEITSUNFALL_STATUS
# Wave 5: Historie, KontoBewegung (+/-), Flexible Merkmale & API-Tokens
from app.models.wave5 import (
    ApiToken,
    KontoBewegung,
    MerkmalDefinition,
    MerkmalWert,
    MitarbeiterHistorie,
)
# Wave 10B: versionierte BMF-Auslandspauschalen (Registry + Jahres-Bestaetigung)
from app.models.bmf import BmfAktualitaetBestaetigung, BmfPauschalenVersion
# Pillar 4: DB-gestuetzte Szenario-Hilfe & Spotlight-Wizards
from app.models.help_scenario import HelpScenario, HelpWizardStep

# Export all models
__all__ = [
    "Base",
    "Tenant",
    "TenantSettings",
    "Mitarbeiter",
    "Kolonne",
    "KolonneMitglied",
    "Auftrag",
    "AuftragStandort",
    "AuftragLeistung",
    "AuftragsLeistung",
    "Zeitbuchung",
    "Zeiteintrag",
    "KorrekturAntrag",
    "Antrag",
    "AuditLog",
    "AuditChangeHistory",
    "TarifRateSliceModel",
    "RuleRiskAcknowledgementModel",
    "WebPushSubscription",
    "AutoPauseKonflikt",
    "NachbearbeitungAntrag",
    "MonatsRetroDelta",
    "AuftragDokument",
    "AuftragAkteEintrag",
    "GPSConsent",
    "Arbeitstag",
    "Arbeitszeitkonto",
    "Arbeitszeitkalender",
    "Feiertag",
    "SchichtDefinition",
    "SchichtZyklus",
    "SchichtGruppe",
    "SchichtZuordnung",
    "SCHICHTARTEN",
    "ZUORDNUNG_TYPEN",
    "JugendschutzProfil",
    "JugendschutzRestriktion", 
    "JugendschutzVerstoss",
    "Altersgruppe",
    "VerstossTyp",
    "Schweregrad",
    "MutterschutzProfil",
    "Beschaeftigungsverbot",
    "Stillzeit",
    "Gefaehrdungsbeurteilung",
    "MutterschutzStatus",
    "BeschaeftigungsverbotTyp",
    "ExportJob",
    "ExportTemplate",
    "ExportProtokoll",
    "ArchivierterExport",
    "Qualifikation",
    "QualifikationSatz",
    "MitarbeiterStundensatz",
    "Verrechnungssatz",
    "Zuschlagssatz",
    "VierAugenFreigabe",
    "ExportBatch",
    "ExportBatchItem",
    "LohnartMapping",
    "UserMfaTotp",
    "UserMfaRecoveryCode",
    "UserPasskey",
    "Zeitmodell",
    "MitarbeiterZeitmodell",
    "PlanQualifikation",
    "Ressource",
    "RessourceQualifikation",
    "RessourceStundensatz",
    "RessourceSperrzeit",
    "MaschinenZeiteintrag",
    "PlanSerie",
    "PlanEintrag",
    "PlanEintragRessource",
    "PlanEinstellung",
    "Maschine",
    "Einsatz",
    "PlanungsAnsicht",
    "MonitorGeraet",
    "AussendienstBuchung",
    "Regiebericht",
    "Arbeitsunfall",
    "VMA_TYPEN",
    "REGIEBERICHT_STATUS",
    "ARBEITSUNFALL_STATUS",
    "Stundenzettel",
    "StundenzettelPos",
    "STUNDENZETTEL_STATUS",
    "KioskZugang",
    "KioskLoginSperre",
    "HinweisQuittung",
    "MitarbeiterZertifikat",
    "ZERTIFIKAT_TYPEN",
    "Abwesenheitsart",
    "Betriebsferien",
    "Urlaubskonto",
    "Monatsabschluss",
    "MitarbeiterHistorie",
    "KontoBewegung",
    "MerkmalDefinition",
    "MerkmalWert",
    "ApiToken",
    "BmfPauschalenVersion",
    "BmfAktualitaetBestaetigung",
    "HelpScenario",
    "HelpWizardStep",
]
