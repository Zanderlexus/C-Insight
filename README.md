# C-Insight

Inoffizieller Club-Guide für Osnabrück (ab 18): Clubs und Termine, Nachtkarte, eigene Pläne,
Chats mit der Crew, Bewertungen nur direkt im Club, Safe-Night-Hilfe.

Live: https://zanderlexus.github.io/C-Insight/ (GitHub Pages, Branch `main`, Ordner `/`)

## Aufbau

| Datei | Inhalt |
|---|---|
| `index.html` | die ganze App (HTML, CSS, JavaScript ohne Framework) |
| `sw.js` | Offline-Modus. Nach Änderungen an Dateien, die nicht `index.html` sind, `CACHE` hochzählen |
| `img/3d/` | Eigene 3D-Objekte (Logo, Geschenk, Kalender …) für Seitenköpfe und Pakete |
| `fonts/`, `vendor/`, `map/` | Schriften, Bibliotheken und Straßenkarte, alles selbst gehostet |
| `icons/` | App-Icons (normal und Weihnachten), siehe `icons/README.md` |
| `supabase/` | Datenbank: Migrationen und Beschreibung, siehe `supabase/README.md` |
| `tests/` | Browser-Test, der alle Seiten durchklickt |

## Regeln für ehrliche Inhalte

Diese Punkte sind rechtlich wichtig und sollten bei jeder Änderung so bleiben:

- **Keine erfundenen Angaben über echte Clubs.** Termine kommen aus den öffentlichen Kalendern der Clubs
  (mit Link und Prüfdatum) oder vom Club-Team. Getränkepreise nur, wenn der Club sie einträgt.
- **Bewertungen** zählen nur mit Standortprüfung im Club. Der Hinweis auf die 100 Credits steht überall,
  wo Bewertungen gezeigt werden.
- **Stimmungsanzeige:** besteht nur aus Bewertungen von Gästen, deren Standort im Club geprüft wurde, immer mit
  der Zahl der Gäste. Keine Schätzung, keine Vorhersage: ohne Bewertungen bleibt sie dunkel. Nur die Adresse mit
  `?demo` zeigt eine erfundene Beispielnacht (überall als „Example“ markiert), um die App Clubs vorzuführen.
- **Rewards** haben immer Code und QR. Solange ein Club nicht mitmacht, steht daneben, dass die Tür Nein sagen
  kann. Mitmachen wird in der App eingeschaltet (Club tools > Door), erst nach einer schriftlichen Zusage.
- **Credits und Spins** dürfen nie mit Geld gekauft werden können.
- Ändert sich, welche Daten verarbeitet werden, müssen `privacyText()` und bei neuen Regeln `termsText()`
  und `TERMS_VERSION` angepasst werden.

## Vor dem Start ausfüllen

`LEGAL` in `index.html`: Name, Anschrift und E-Mail für Impressum, Datenschutz und Nutzungsbedingungen.
Solange dort eckige Klammern stehen, zeigt die App die Lücken gelb an.

## Testen

```
python3 -m http.server 8770
node tests/app.test.js http://localhost:8770/
```

Der Test braucht Playwright und verändert nichts in der Datenbank.
