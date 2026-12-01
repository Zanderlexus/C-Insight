# C-Insight

Nightlife-Konzept-App: Clubs entdecken, Nachtkarte, Demo-Tickets, Drinks bewerten, Chats und Belohnungsrad.

## Auf GitHub Pages veröffentlichen

1. Auf github.com ein neues Repository anlegen, z. B. `c-insight` (öffentlich).
2. **Add file → Upload files** und den **Inhalt** dieses Ordners hochladen
   (`index.html`, `manifest.webmanifest`, `sw.js`, `.nojekyll`, `README.md` und den Ordner `icons`).
   `index.html` muss direkt im Hauptverzeichnis liegen, nicht in einem Unterordner.
3. **Settings → Pages → Build and deployment**: Source „Deploy from a branch“,
   Branch `main`, Ordner `/ (root)`, **Save**.
4. Nach ca. 1–2 Minuten ist die App erreichbar unter
   `https://<dein-github-name>.github.io/c-insight/`

## Zum Home-Bildschirm hinzufügen

- **iPhone/iPad:** Link in Safari öffnen → Teilen → „Zum Home-Bildschirm“.
- **Android:** Link in Chrome öffnen → Menü ⋮ → „App installieren“ bzw. „Zum Startbildschirm hinzufügen“.

Das C-Insight-Logo erscheint als Icon, die App startet ohne Browserleiste und
öffnet sich nach dem ersten Besuch auch offline.

## Updates

Neue `index.html` hochladen (alte Datei ersetzen). Nach größeren Änderungen in `sw.js`
die Zeile `const CACHE = "c-insight-v6";` hochzählen (v7, v8 …), damit alle Geräte
sicher die neue Version laden.

## Hinweise

- Fortschritt (Tickets, Reviews, Credits) wird im Browser des jeweiligen Geräts gespeichert.
  Die GitHub-Pages-Version startet daher mit leerem Fortschritt; sie teilt keine Daten mit der claude.ai-Version.
- Alle Events, Bewertungen, Freunde und Belohnungen sind Demo-Daten.
