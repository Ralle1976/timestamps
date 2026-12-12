# Rate Limiting - TimeStamps API

## Übersicht

TimeStamps API verwendet **SlowAPI** für Rate Limiting, um die API vor Missbrauch und Denial-of-Service (DoS) Attacken zu schützen.

### Warum Rate Limiting?

- **Schutz vor Missbrauch**: Verhindert, dass einzelne User/IPs die API überlasten
- **Fairness**: Stellt sicher, dass alle User gleichen Zugang haben
- **Kostenkontrolle**: Reduziert unnötige Server-Last und Kosten
- **DDoS-Schutz**: Erschwert Distributed Denial-of-Service Angriffe

---

## Rate Limit Strategie

### Endpoint-Kategorien

| Kategorie | Limit | Beschreibung |
|-----------|-------|--------------|
| **Clock-In** | 10/minute | Zeit-Stempeln (kritisch) |
| **History** | 60/minute | Abfragen von Zeiteinträgen |
| **Create** | 30/minute | Erstellen von Ressourcen |
| **Update** | 60/minute | Bearbeiten von Ressourcen |
| **Delete** | 10/minute | Löschen (kritisch) |
| **Export** | 5/minute | Datenexport (rechenintensiv) |
| **Admin** | 100/minute | Admin-Operationen |
| **Login** | 5/minute | Login-Versuche (Brute-Force Schutz) |

---

## Endpoints und ihre Limits

### Zeiterfassung

| Endpoint | Method | Limit | Beschreibung |
|----------|--------|-------|--------------|
| `/api/v1/zeiterfassung/clockin` | POST | 10/min | Zeit stempeln |
| `/api/v1/zeiterfassung/history` | GET | 60/min | Historie abrufen |
| `/api/v1/zeiterfassung/entries/{id}` | PATCH | 60/min | Eintrag bearbeiten |
| `/api/v1/zeiterfassung/entries/{id}` | DELETE | 10/min | Eintrag löschen |

### Anträge

| Endpoint | Method | Limit | Beschreibung |
|----------|--------|-------|--------------|
| `/api/v1/antraege` | GET | 60/min | Anträge abrufen |
| `/api/v1/antraege` | POST | 30/min | Antrag erstellen |
| `/api/v1/antraege/{id}` | GET | 60/min | Einzelner Antrag |
| `/api/v1/antraege/{id}/approve` | PATCH | 100/min | Genehmigen (Admin) |
| `/api/v1/antraege/{id}/withdraw` | PATCH | 60/min | Zurückziehen |

### Kolonnen

| Endpoint | Method | Limit | Beschreibung |
|----------|--------|-------|--------------|
| `/api/v1/kolonnen` | GET | 60/min | Kolonnen abrufen |
| `/api/v1/kolonnen` | POST | 30/min | Kolonne erstellen (Admin) |
| `/api/v1/kolonnen/{id}` | GET | 60/min | Einzelne Kolonne |
| `/api/v1/kolonnen/{id}` | PATCH | 60/min | Kolonne bearbeiten (Admin) |
| `/api/v1/kolonnen/{id}` | DELETE | 10/min | Kolonne deaktivieren (Admin) |

### Aufträge

| Endpoint | Method | Limit | Beschreibung |
|----------|--------|-------|--------------|
| `/api/v1/auftraege` | GET | 60/min | Aufträge abrufen |
| `/api/v1/auftraege` | POST | 30/min | Auftrag erstellen (Admin) |
| `/api/v1/auftraege/{id}` | GET | 60/min | Einzelner Auftrag |
| `/api/v1/auftraege/{id}` | PATCH | 60/min | Auftrag bearbeiten (Admin) |
| `/api/v1/auftraege/{id}` | DELETE | 10/min | Auftrag deaktivieren (Admin) |

---

## Exempt Endpoints (KEINE Limits)

Die folgenden Endpoints haben **keine Rate Limits**:

- `/` - Root endpoint
- `/health` - Health check
- `/ready` - Readiness check
- `/api/v1/docs` - API-Dokumentation
- `/api/v1/redoc` - ReDoc-Dokumentation
- `/api/v1/openapi.json` - OpenAPI-Spezifikation

> **Warum keine Limits?** Diese Endpoints werden von Monitoring-Tools (Load Balancer, Health Checks) regelmäßig abgerufen und dürfen nicht blockiert werden.

---

## Wie Rate Limiting funktioniert

### 1. Per IP-Adresse

Rate Limits werden **pro IP-Adresse** gezählt:

```
IP 198.51.100.1 → 10 Clock-Ins in 1 Minute → ✅ OK
IP 198.51.100.1 → 11. Clock-In → ❌ 429 Too Many Requests
IP 198.51.100.2 → 1 Clock-In → ✅ OK (andere IP)
```

### 2. Sliding Window

TimeStamps verwendet ein **Sliding Window** von 1 Minute:

```
00:00 → Request 1-10 ✅
00:30 → Request 11 ❌ (innerhalb der letzten Minute zu viele Requests)
01:01 → Request 1 ✅ (Window verschoben, Zähler zurückgesetzt)
```

### 3. Redis-Backend (Production)

In Production wird **Redis** für persistentes Rate-Limiting verwendet:

- **Vorteil**: Rate Limits gelten über alle Server-Instanzen hinweg
- **Fallback**: Falls Redis nicht verfügbar, fällt das System auf In-Memory zurück

---

## Was passiert bei Überschreitung?

### 1. Response: 429 Too Many Requests

```json
{
  "error": "rate_limit_exceeded",
  "message": "Too many requests. Please try again later.",
  "retry_after_seconds": 60,
  "endpoint": "/api/v1/zeiterfassung/clockin",
  "timestamp": "2024-01-01T12:00:00Z"
}
```

### 2. Headers

```
HTTP/1.1 429 Too Many Requests
Retry-After: 60
X-RateLimit-Limit: 10
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1704110460
```

### 3. Logging & Monitoring

- **Automatisches Logging**: Jede Rate-Limit-Verletzung wird geloggt
- **Anomalie-Erkennung**: Verdächtige Muster (z.B. >10 Violations in 5 Min) triggern Alerts
- **Admin-Benachrichtigung**: Bei extremen Überschreitungen

---

## Best Practices für Clients

### 1. Exponential Backoff

Bei 429-Fehler: Warte und versuche es erneut mit exponentiell steigenden Wartezeiten.

```javascript
async function retryRequest(fn, maxRetries = 3) {
  for (let i = 0; i < maxRetries; i++) {
    try {
      return await fn();
    } catch (error) {
      if (error.status === 429 && i < maxRetries - 1) {
        const waitTime = Math.pow(2, i) * 1000; // 1s, 2s, 4s
        await sleep(waitTime);
      } else {
        throw error;
      }
    }
  }
}
```

### 2. Request Batching

Statt vieler einzelner Requests: Bündle Requests wo möglich.

```javascript
// ❌ Schlecht: 100 einzelne Requests
for (const user of users) {
  await api.get(`/users/${user.id}`);
}

// ✅ Gut: 1 Request mit Pagination
const users = await api.get('/users?limit=100');
```

### 3. Caching

Nutze Caching, um wiederholte Requests zu vermeiden.

```javascript
// Cache für 5 Minuten
const cachedData = localStorage.getItem('kolonnen');
if (cachedData && Date.now() - cachedData.timestamp < 300000) {
  return JSON.parse(cachedData.data);
}
```

### 4. Respect Retry-After Header

```javascript
if (response.status === 429) {
  const retryAfter = response.headers.get('Retry-After');
  await sleep(retryAfter * 1000);
  return retryRequest();
}
```

---

## Monitoring & Alerts

### Monitoring Dashboard

Zugriff auf Rate-Limit-Statistiken:

```bash
GET /api/v1/admin/rate-limit-stats
```

**Response:**

```json
{
  "period": "last_1_hour",
  "total_violations": 23,
  "active_violating_ips": 3,
  "top_violating_ips": [
    {"ip": "192.0.2.100", "count": 15},
    {"ip": "192.0.2.5", "count": 5}
  ],
  "top_endpoints": [
    {"endpoint": "/api/v1/zeiterfassung/clockin", "count": 18}
  ]
}
```

### Alerts

Alerts werden getriggert bei:

- **>10 Violations in 5 Minuten** (gleiche IP)
- **>20 Violations in 1 Stunde** (gleiche IP)
- **>5 Violations in 1 Minute** (gleicher User)

---

## Konfiguration

### Environment Variables

```bash
# Redis (Production)
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=your_redis_password

# Rate Limiting
RATE_LIMIT_PER_MINUTE=100  # Default für unkonfigurierte Endpoints
```

### Anpassen der Limits

Limits können in `/backend/app/core/rate_limits.py` angepasst werden:

```python
RATE_LIMITS = {
    "clockin": "10/minute",  # Erhöhe auf 20/minute
    "history": "60/minute",
    # ...
}
```

> **WICHTIG**: Nach Änderungen muss die Anwendung neu gestartet werden.

---

## Troubleshooting

### Problem: Zu viele 429-Fehler

**Ursachen:**
- Client macht zu viele Requests
- Polling-Intervall zu kurz
- Bug im Client (infinite loop)

**Lösung:**
1. Prüfe Client-Code auf excessive requests
2. Implementiere exponential backoff
3. Nutze Caching
4. Erhöhe Limits (nur wenn gerechtfertigt)

### Problem: Rate Limits greifen nicht

**Ursachen:**
- Redis nicht verbunden (In-Memory-Modus)
- Multiple Server-Instanzen ohne Redis
- Falsche IP-Erkennung (hinter Proxy/Load Balancer)

**Lösung:**
1. Prüfe Redis-Connection: `GET /health`
2. Konfiguriere X-Forwarded-For Header im Load Balancer
3. Aktiviere Redis für Production

### Problem: Redis-Verbindung schlägt fehl

**Fehler:**
```
redis_connection_failed: Falling back to in-memory rate limiting
```

**Lösung:**
1. Prüfe Redis-Service: `redis-cli ping`
2. Prüfe REDIS_HOST und REDIS_PORT
3. Prüfe Firewall/Netzwerk
4. Fallback auf In-Memory ist OK für Development

---

## FAQ

### Kann ich höhere Limits bekommen?

Ja, kontaktiere den Admin. Für berechtigte Use-Cases können Limits erhöht werden.

### Gelten Limits pro User oder pro IP?

**Pro IP-Adresse**. Das verhindert, dass ein User mit mehreren Accounts die Limits umgeht.

### Was ist der Unterschied zwischen In-Memory und Redis?

| Feature | In-Memory | Redis |
|---------|-----------|-------|
| **Persistenz** | Nein (Neustart = Reset) | Ja |
| **Multi-Server** | Nein (jeder Server eigener Counter) | Ja (shared) |
| **Performance** | Sehr schnell | Schnell |
| **Production** | Nicht empfohlen | Empfohlen |

### Werden Rate Limits auch auf WebSockets angewandt?

Aktuell: **Nein**. WebSocket-Verbindungen haben separate Limits (Connection-basiert).

---

## Security Considerations

### 1. DDoS-Schutz

Rate Limiting ist **erste Verteidigungslinie**, aber nicht ausreichend:

- Nutze zusätzlich: WAF (Web Application Firewall)
- Cloudflare/CDN mit DDoS-Schutz
- IP-Blocking bei extremem Missbrauch

### 2. Brute-Force-Schutz

Login-Endpoint hat extra niedriges Limit (5/min):

```
5 falsche Login-Versuche → 429 Too Many Requests
→ Verhindert Brute-Force-Angriffe auf Passwörter
```

### 3. Enumeration-Schutz

Limits verhindern Enumeration-Angriffe:

```
Attacker versucht 1000 User-IDs zu testen
→ Nach 60 Requests: 429 Too Many Requests
→ Angriff deutlich verlangsamt
```

---

## Weiterführende Links

- [SlowAPI Dokumentation](https://slowapi.readthedocs.io/)
- [OWASP Rate Limiting Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html)
- [API Rate Limiting Best Practices](https://cloud.google.com/architecture/rate-limiting-strategies-techniques)

---

**Letzte Aktualisierung:** 2024-11-19
**Version:** 1.0
