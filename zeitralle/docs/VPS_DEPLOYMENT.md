# TimeStamps - VPS Deployment mit MANUELLEN SSL-Zertifikaten

## ZIEL

TimeStamps auf VPS (76.13.151.205) deployen mit:
- **MANUELLE SSL-Zertifikate** (vom User erstellt)
- **Docker Compose**
- **Nginx Reverse Proxy**
- **Demo-Disclaimer**
- **Datenschutz & Impressum**

---

## URLS

| Service | URL (HTTPS) |
|---------|-------------|
| Frontend | https://zeit.example.com |
| Backend API | https://zeit.example.com/api/v1 |
| API Docs | https://zeit.example.com/api/v1/docs |
| Health Check | https://zeit.example.com/health |
| Datenschutz | https://zeit.example.com/datenschutz.html |
| Impressum | https://zeit.example.com/impressum.html |

---

## PRE-DEPLOYMENT CHECKLISTE

### 1. SSL-Zertifikate erstellen (VOM USER!)

**Option A: Hostinger SSL-Zertifikat (empfohlen)**

1. Hostinger Dashboard → Domains
2. `zeit.example.com` auswählen
3. SSL/TLS → Let's Encrypt oder Eigenes Zertifikat
4. Zertifikat herunterladen (.pem/.crt Files)
5. Speichern in `nginx/ssl/` auf VPS

**Option B: Selbst erstellt (OpenSSL)**

```bash
# Auf dem VPS oder Lokal:
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout nginx/ssl/privkey.pem \
  -out nginx/ssl/fullchain.pem \
  -subj "/C=DE/ST=Bundesland/L=Ort/O=Deine Firma/CN=zeit.example.com"
```

### 2. SSL-Files in Verzeichnis kopieren

```bash
# Auf VPS:
mkdir -p nginx/ssl

# Vom Hostinger heruntergeladene Files:
# - fullchain.pem
# - privkey.pem

# In nginx/ssl/ kopieren
cp /pfad/zum/zertifikat/fullchain.pem nginx/ssl/
cp /pfad/zum/zertifikat/privkey.pem nginx/ssl/

# Permissions setzen (wichtig!)
chmod 600 nginx/ssl/privkey.pem
chmod 644 nginx/ssl/fullchain.pem
```

### 3. Supabase Projekt (MUSS!)

**Zeitbedarf:** 30 Minuten

```bash
# Supabase Projekt erstellen
# → https://app.supabase.com/new
# WICHTIG: Region = Europe (Frankfurt)

# Credentials notieren
SUPABASE_URL=https://xxxxxxxxxxxxx.supabase.co
SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
SUPABASE_SERVICE_ROLE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
DATABASE_URL=postgresql://postgres:[PASSWORD]@db.xxxxx.supabase.co:5432/postgres
```

### 4. GitHub Repository

**Repo:** https://github.com/Ralle1976/timestamps
**Branch:** main

---

## DEPLOYMENT-SCHRITTE

### Schritt 1: VPS vorbereiten

```bash
# Auf VPS einloggen
ssh -i ~/.ssh/vps_key root@76.13.151.205

# Projekt klonen
cd /var/www
git clone https://github.com/Ralle1976/timestamps.git
cd Zeiterfassung/zeitralle

# SSL-Verzeichnis erstellen
mkdir -p nginx/ssl

# Vom Hostinger oder selbst erstellt:
# fullchain.pem und privkey.pem nach nginx/ssl/ kopieren

# Permissions setzen
chmod 600 nginx/ssl/privkey.pem
chmod 644 nginx/ssl/fullchain.pem
```

### Schritt 2: Environment file erstellen

```bash
# Environment file erstellen
nano .env.production

# Folgende Variablen eintragen:
DATABASE_URL=postgresql://postgres:[PASSWORD]@[SUPABASE_HOST]:5432/postgres
SUPABASE_URL=https://[PROJECT].supabase.co
SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
SUPABASE_SERVICE_ROLE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
JWT_SECRET=<mindestens-32-zufaellige-zeichen>
ENVIRONMENT=production
BACKEND_CORS_ORIGINS=["https://zeit.example.com"]
VITE_SUPABASE_URL=https://[PROJECT].supabase.co
VITE_SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
VITE_API_URL=https://zeit.example.com/api/v1

# Save: CTRL+O, ENTER, CTRL+X
```

### Schritt 3: Docker Compose starten

```bash
# Docker Compose ausführen
docker-compose build
docker-compose up -d

# Check ob Container laufen
docker ps
# Sollte 3 Container zeigen: backend, frontend, nginx
```

### Schritt 4: Test

```bash
# HTTP sollte zu HTTPS redirecten
curl -I http://zeit.example.com
# Erwartet: 301 Moved Permanently → https://zeit.example.com

# HTTPS sollte funktionieren
curl -I https://zeit.example.com
# Erwartet: 200 OK

# Health Check
curl https://zeit.example.com/health
# Erwartet: {"status":"healthy",...}

# Im Browser öffnen
# https://zeit.example.com
```

---

## POST-DEPLOYMENT CHECKLISTE

### Security Check:
- [ ] Frontend lädt (HTTPS) ✅
- [ ] SSL-Zertifikat gültig (grünes Schloss) ✅
- [ ] HTTP → HTTPS Redirect funktioniert ✅
- [ ] Security Headers gesetzt (HSTS, X-Frame-Options) ✅
- [ ] Demo-Banner sichtbar (Footer) ✅
- [ ] No-Index (robots.txt + Meta Tags) ✅
- [ ] Datenschutz-Seite erreichbar ✅
- [ ] Impressum-Seite erreichbar ✅

### Functional Check:
- [ ] Health Check erreichbar (200 OK) ✅
- [ ] API Docs erreichbar ✅
- [ ] Login funktioniert (mit Supabase User) ✅
- [ ] Zeiterfassung möglich (Kommen/Gehen) ✅

---

## CONTAINER MANAGEMENT

### Alle Container stoppen:
```bash
docker-compose down
```

### Alle Container starten:
```bash
docker-compose up -d
```

### Logs ansehen:
```bash
# Nginx Logs
docker logs zeitralle-nginx -f

# Backend Logs
docker logs zeitralle-backend -f

# Frontend Logs
docker logs zeitralle-frontend -f
```

### Container neu builden:
```bash
docker-compose down
docker-compose build
docker-compose up -d
```

---

## GIT UPDATE AUF VPS

```bash
# Auf VPS
cd /var/www/Zeiterfassung/zeitralle

# Pull neuesten Code
git pull origin main

# Environment file nicht überschreiben!
# (git status prüfen)

# Container rebuild
docker-compose down
docker-compose build
docker-compose up -d

# Nginx restart
docker-compose restart nginx
```

---

## TROUBLESHOOTING

### Problem: Frontend lädt nicht
```bash
# Logs prüfen
docker logs zeitralle-frontend -f

# Container neustarten
docker-compose restart frontend
```

### Problem: Backend API nicht erreichbar
```bash
# Backend Logs
docker logs zeitralle-backend -f

# Environment Variables prüfen
docker exec zeitralle-backend env | grep DATABASE_URL
```

### Problem: SSL-Zertifikat nicht gültig
```bash
# SSL-Zertifikate prüfen
ls -la nginx/ssl/
# Sollte zeigen: fullchain.pem, privkey.pem

# Nginx Config prüfen
docker exec zeitralle-nginx cat /etc/nginx/nginx.conf

# Container neustarten
docker-compose restart nginx
```

### Problem: HTTP nicht zu HTTPS redirectet
```bash
# Nginx Config prüfen
docker exec zeitralle-nginx cat /etc/nginx/nginx.conf

# Prüfen ob HTTP → HTTPS Redirect konfiguriert ist

# Container neustarten
docker-compose restart nginx
```

### Problem: SSL-Files nicht gefunden
```bash
# Prüfen ob Verzeichnis existiert
ls -la nginx/ssl/

# Falls nicht:
mkdir -p nginx/ssl
# Files wieder hineinkopieren
```

---

## SECURITY FEATURES

### SSL/TLS:
- ✅ Manuelle SSL-Zertifikate (vom User erstellt)
- ✅ TLS 1.2 & 1.3 (nur sichere Versionen)
- ✅ HTTP → HTTPS Redirect (Strict)
- ✅ HSTS Header (31536000 Sekunden = 1 Jahr)

### Security Headers:
- ✅ Strict-Transport-Security (HSTS)
- ✅ X-Frame-Options (SAMEORIGIN)
- ✅ X-Content-Type-Options (nosniff)
- ✅ X-XSS-Protection (block mode)
- ✅ Referrer-Policy (no-referrer-when-downgrade)

### SEO/Privacy:
- ✅ No-Index (robots.txt + Meta Tags)
- ✅ Demo-Banner prominent
- ✅ Datenschutz (DSGVO-konform)
- ✅ Impressum (rechtlich sauber)

---

## AKTUELLE STATUS

**Stand:** 01.03.2026 | 14:30 UTC
**Domain:** zeit.example.com
**VPS:** 76.13.151.205
**Status:** Bereit für Deployment mit MANUELLEN SSL-Zertifikaten

---

**Erstellt von:** WortDrauf AI
**SSL-Typ:** Manuell (vom User erstellt)
**Kein Certbot** → Viel einfacher!
