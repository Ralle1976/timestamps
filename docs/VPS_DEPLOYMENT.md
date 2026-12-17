# TimeStamps – VPS-Deployment mit Nginx & TLS-Zertifikaten

Anleitung für den Betrieb von TimeStamps auf einem eigenen Linux-VPS hinter Host-Nginx mit TLS/HTTPS (`Let's Encrypt` oder eigene Zertifikate).

---

## URLs (Beispiel mit `<IHRE-DOMAIN>`)

| Service | URL |
|---|---|
| Frontend | `https://<IHRE-DOMAIN>/` |
| Backend API | `https://<IHRE-DOMAIN>/api/v1` |
| OpenAPI Docs | `https://<IHRE-DOMAIN>/api/v1/docs` |
| Health Check | `https://<IHRE-DOMAIN>/health` |

---

## 1. Host-Nginx & Zertifikate einrichten

- Kopiere die Vorlage [`../nginx/timestamps.example.conf`](../nginx/timestamps.example.conf) nach `/etc/nginx/sites-available/timestamps` (Domain `zeit.example.com` durch deine Domain ersetzen).
- Zertifikate per Certbot (`certbot --nginx -d <IHRE-DOMAIN>`) oder manuell bereitstellen (`chmod 600 privkey.pem`).
- Wichtig: `client_max_body_size 15m;` beibehalten, damit Bauakten-Dokumente bis 10 MB sauber hochgeladen werden können.

---

## 2. Compose-Stack mit PostgreSQL 16 & Redis 7 starten

Für das 5-Minuten-Komplettpaket mit Caddy steht alternativ [`../SELF_HOSTING.md`](../SELF_HOSTING.md) bereit. Für Host-Nginx + `docker-compose.server.yml`:

```bash
cd /opt/zeiterfassung/timestamps
# /opt/zeiterfassung/data/deploy.env anlegen (siehe .env.example; DB_PASSWORD, JWT_SECRET, FRONTEND_URL, BACKEND_CORS_ORIGINS)
docker compose --env-file /opt/zeiterfassung/data/deploy.env -f docker-compose.server.yml up -d --build
```

Danach Migration & Least-Privilege-Rolle nach [`deployment/RELEASE.md`](deployment/RELEASE.md) anwenden.
