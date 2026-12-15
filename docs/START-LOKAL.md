# LeadFactory lokal starten

**Diese Datei ist die feste Referenz für Terminal-Befehle** — du musst sie nicht aus dem Chat kopieren.

Pfad (anpassen, wenn dein Projekt woanders liegt):

`~/leadfactory`

---

## Wann musst du neu starten?

| Situation | Backend | Frontend |
|-----------|---------|----------|
| Beide Terminals laufen schon, Backend zeigt „läuft bereits“ oder „startup complete“ | **Nein** — `--reload` lädt Code-Änderungen nach | **Nein** — Vite lädt UI nach |
| „Failed to fetch“, Login kaputt, Port-Konflikt | **Ja** — `./start-dev.sh` | Nur F5, außer Frontend-Terminal fehlt |
| Erste Einrichtung / Terminals waren zu | **Ja** | **Ja** |
| DB-Migration (einmalig) | Einmal `alembic upgrade head`, danach Backend **einmal** neu (oder reload reicht meist) | — |

**Nach Code-Änderungen:** Wenn Backend **bereits** mit `./start-dev.sh` läuft → meist **kein** Neustart (`--reload`). Nur neu starten, wenn nichts mehr antwortet oder du unsicher bist.

---

## Option A — Zwei Terminals (empfohlen zum Kopieren)

### Terminal 1 — Backend

```bash
cd ~/leadfactory/backend
./start-dev.sh
```

- **„Backend läuft bereits“** → fertig, Terminal offen lassen.
- **„Application startup complete“** → fertig, Terminal offen lassen.
- **Nicht** danach nochmal `uvicorn …` (sonst: `Address already in use`).

### Terminal 2 — Frontend

```bash
cd ~/leadfactory/frontend
npm run dev
```

Browser: **http://localhost:5173** → einloggen (nur dieser Port — `strictPort`, kein 5174).

Läuft ein zweites Vite auf **5174**, beenden: `lsof -ti :5174 | xargs kill` und nur `npm run dev` einmal starten.

**Erster Start:** Auf **Home** startet automatisch die **Tour** (8 Schritte). Jederzeit erneut über den Button **„Tour“** oben rechts auf Home.

---

## Option B — Ein Terminal (beides zusammen)

```bash
cd ~/leadfactory
chmod +x start.sh   # nur einmal
./start.sh
```

Beendet mit **Ctrl+C** beide Prozesse.

---

## Migration (nur bei DB-Fehlern / nach Pull)

```bash
cd ~/leadfactory/backend
source venv/bin/activate
alembic upgrade head
```

Bereits erledigt für `20250604_0017` (Kampagnen-Planung), wenn du keinen Fehler siehst → überspringen.

---

## Fehler „Failed to fetch“

→ Backend läuft nicht. Terminal 1: `./start-dev.sh`, Browser **F5**.

## .env

Liegt unter `backend/.env` — **nichts aus dem Chat kopieren**, außer die Datei fehlt (`cp .env.example .env`).
