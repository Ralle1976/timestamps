# Sicherheitsrichtlinie (Security Policy)

## Sicherheitslücken verantwortungsvoll melden

**Bitte melden Sie Sicherheitslücken niemals als öffentliches GitHub Issue oder im Pull Request.**

Nutzen Sie für Meldungen ausschließlich **GitHub Private Vulnerability Reporting** (*Security → Advisories → Report a vulnerability* im Repository) oder wenden Sie sich direkt an den Maintainer (`@Ralle1976`).

Bitte geben Sie bei Ihrer Meldung nach Möglichkeit an:
- Betroffene Komponente / Endpunkt / Dateipfad
- Reproduktionsschritte oder Proof-of-Concept (ohne produktive Fremddaten)
- Einschätzung der Auswirkung (z. B. Tenant-Isolation, RBAC-Bypass, SSRF, CSV-Injection, Audit-Integrität)

## Schutzschwerpunkte

- **Mandanten-Isolation:** Serverseitige `tenant_id`-Filterung in allen Datenbankzugriffen.
- **Rollen- & Admin-Trennung:** DB-gestützte Rollenauflösung (`MitarbeiterRolle`), Trennung von Admin- und Mitarbeiter-Login sowie Read-Only-Prüferrolle.
- **GoBD-Audit-Integrität:** Verkettete Hash-Chain (`audit_log`) und Storno-statt-Löschung.
- **E-Mail & SSRF-Schutz:** Validierung externer SMTP-Ziele, Verschlüsselung gespeicherter Mandanten-Credentials (`SETTINGS_ENCRYPTION_KEY`), generische Passwort-Reset-Antworten.
- **Zero-Leak-CI:** Jeder Commit und Pull Request wird automatisiert auf Secrets, interne Hosts und lokale Pfade geprüft.
