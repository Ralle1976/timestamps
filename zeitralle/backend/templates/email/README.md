# GDPR Email Templates

## Übersicht

Dieses Verzeichnis enthält Email-Templates für den DSGVO-konformen Löschprozess gemäß Art. 17 DSGVO.

## Templates

### 1. `deletion_request_received.html`

**Zweck**: Bestätigung an User, dass Löschantrag eingegangen ist

**Versandt**: Sofort nach Einreichung des Löschantrags

**Variablen**:
- `{{ user_name }}` - Name des Users
- `{{ request_id }}` - UUID des Löschantrags
- `{{ requested_at }}` - Zeitstempel der Einreichung
- `{{ requested_reason }}` - Begründung des Users

**Rechtliche Grundlage**: Art. 12(3) DSGVO - Bestätigung innerhalb 30 Tage

---

### 2. `deletion_approved.html`

**Zweck**: Benachrichtigung an User, dass Löschantrag genehmigt wurde

**Versandt**: Nach Admin-Genehmigung und erfolgreicher Pseudonymisierung

**Variablen**:
- `{{ user_name }}` - Name des Users
- `{{ request_id }}` - UUID des Löschantrags
- `{{ approved_at }}` - Zeitstempel der Genehmigung
- `{{ executed_at }}` - Zeitstempel der Ausführung
- `{{ admin_name }}` - Name des genehmigenden Admins
- `{{ records_modified.mitarbeiter }}` - Anzahl pseudonymisierter Mitarbeiter-Datensätze
- `{{ records_modified.zeiteintrag }}` - Anzahl bearbeiteter Zeiteinträge
- `{{ records_modified.antrag }}` - Anzahl bearbeiteter Anträge

**Rechtliche Grundlage**: Art. 17 DSGVO - Recht auf Löschung

---

### 3. `deletion_rejected.html`

**Zweck**: Benachrichtigung an User, dass Löschantrag abgelehnt wurde

**Versandt**: Nach Admin-Ablehnung

**Variablen**:
- `{{ user_name }}` - Name des Users
- `{{ request_id }}` - UUID des Löschantrags
- `{{ rejected_at }}` - Zeitstempel der Ablehnung
- `{{ admin_name }}` - Name des ablehnenden Admins
- `{{ rejection_reason }}` - Begründung der Ablehnung (PFLICHT!)

**Rechtliche Grundlage**:
- Art. 17(3) DSGVO - Ausnahmen vom Recht auf Löschung
- Art. 12(4) DSGVO - Begründung bei Ablehnung ist PFLICHT!

**WICHTIG**: Begründung ist verpflichtend nach Art. 12(4) DSGVO!

---

### 4. `deletion_request_admin_notification.html`

**Zweck**: Benachrichtigung an Admin/Kolonnenführer über neuen Löschantrag

**Versandt**: Sofort nach Einreichung des Löschantrags

**Variablen**:
- `{{ user_name }}` - Name des Users
- `{{ user_email }}` - Email des Users
- `{{ request_id }}` - UUID des Löschantrags
- `{{ requested_at }}` - Zeitstempel der Einreichung
- `{{ requested_reason }}` - Begründung des Users
- `{{ deadline_date }}` - Deadline für Bearbeitung (30 Tage)
- `{{ approve_url }}` - Link zur Genehmigung
- `{{ reject_url }}` - Link zur Ablehnung

**Rechtliche Grundlage**: Art. 12(3) DSGVO - Bearbeitung innerhalb 30 Tage

---

### 5. `password_reset.html`

**Zweck**: Self-Service Passwort-Reset (S7) — Link zum Festlegen eines neuen Passworts

**Versandt**: Nach POST `/api/v1/auth/password-reset-request` (Antwort ist generisch, keine User-Enumeration)

**Variablen**:
- `{{ user_name }}` - Anzeigename des Mitarbeiters (Fallback: E-Mail)
- `{{ tenant_name }}` - Mandantenname (leer wenn unbekannt; bei Mehrfach-Tenant-E-Mails pro Konto eine Mail)
- `{{ reset_url }}` - Frontend-Link `{FRONTEND_URL}{RESET_PASSWORD_PATH}?token=<JWT>`
- `{{ expires_minutes }}` - TTL des Tokens (`PASSWORD_RESET_TOKEN_EXPIRE_MINUTES`, Default 60)

**Technik**: JWT type="password_reset" + `mid`-Claim (mitarbeiter.id); Transport via `app/services/email_service.py` (smtplib im Thread), Inhalt via `app/services/password_reset_service.py`. Fehlt das Template, erzeugt der Service einen Inline-HTML-Fallback.

---

## Template-Variablen Format

### Datum/Zeit
- Format: ISO 8601 (z.B. `2025-01-19T10:30:00Z`)
- In Templates: `{{ requested_at }}`
- Deutsche Darstellung: wird im Template automatisch formatiert

### UUID
- Format: `123e4567-e89b-12d3-a456-426614174000`
- In Templates: `{{ request_id }}`

### Text
- Alle Texte werden XSS-sanitized
- HTML-Tags werden entfernt
- Maximal 1000 Zeichen für Begründungen

---

## Integration

### Python/FastAPI

```python
from jinja2 import Environment, FileSystemLoader

# Setup Jinja2
template_env = Environment(
    loader=FileSystemLoader('/path/to/templates/email')
)

# Render template
template = template_env.get_template('deletion_request_received.html')
html = template.render(
    user_name="Max Mustermann",
    request_id="123e4567-...",
    requested_at="2025-01-19T10:30:00Z",
    requested_reason="Ich möchte meine Daten löschen..."
)

# Send email
send_email(
    to="user@example.com",
    subject="Löschantrag erhalten - TimeStamps",
    html=html
)
```

### SMTP-Konfiguration

Empfohlen:
- **Provider**: SendGrid, AWS SES, Mailgun
- **TLS**: Pflicht
- **DKIM**: Empfohlen
- **SPF**: Pflicht
- **DMARC**: Empfohlen

---

## Rechtliche Anforderungen

### DSGVO Art. 12(3)
- **Frist**: Bearbeitung innerhalb **30 Tage**
- **Verlängerung**: +60 Tage bei komplexen Fällen (max. 90 Tage)
- **Bestätigung**: Innerhalb 1 Monat

### DSGVO Art. 12(4)
- **Ablehnung**: Begründung ist **PFLICHT**
- **Information**: User muss über Rechte informiert werden
- **Beschwerderecht**: Hinweis auf Aufsichtsbehörde

### DSGVO Art. 17(3)
- **Ausnahmen**: z.B. rechtliche Verpflichtungen (HGB §257)
- **Begründung**: Muss klar und verständlich sein

---

## Barrierefreiheit

Alle Templates erfüllen:
- ✅ WCAG 2.1 Level AA
- ✅ Responsive Design (Mobile-friendly)
- ✅ Klare Sprache (kein Fachjargon)
- ✅ Strukturierte Inhalte (H1, H2, Listen)

---

## Testing

### Manuelle Tests

```bash
# Template rendern (Test)
python scripts/test_email_templates.py
```

### Variablen-Check

```python
# Prüfe, ob alle Variablen korrekt sind
required_vars = {
    'deletion_request_received.html': [
        'user_name', 'request_id', 'requested_at', 'requested_reason'
    ],
    'deletion_approved.html': [
        'user_name', 'request_id', 'approved_at', 'executed_at',
        'admin_name', 'records_modified'
    ],
    'deletion_rejected.html': [
        'user_name', 'request_id', 'rejected_at', 'admin_name',
        'rejection_reason'
    ]
}
```

---

## Lokalisierung

Aktuell unterstützt:
- 🇩🇪 Deutsch (de)

Geplant:
- 🇬🇧 Englisch (en)
- 🇫🇷 Französisch (fr)

---

## Changelog

| Version | Datum | Änderung |
|---------|-------|----------|
| 1.0 | 2025-01-19 | Initiale Templates erstellt |

---

## Support

Bei Fragen zu den Templates:
- **Email**: dev@zeitralle.de
- **Dokumentation**: `/docs/compliance/GDPR_DELETION_PROCESS.md`

---

**Autor**: Ralle
**Datum**: 2025-01-19
**Status**: ✅ Produktionsbereit
