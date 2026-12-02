# Trading-Bot: Spezifikation und Architektur (Phase 1)

Stand: 2. Dezember 2026. Status: **Entwurf, wartet auf Freigabe durch Dominik.**

Dieses Dokument legt fest, *was* der Bot tun soll und *wie* er aufgebaut wird.
Es gibt noch keinen Code. Nach deiner Freigabe beginnt Phase 2.

---

## 1. Ziel in einem Satz

Ein kleiner Bot, der auf Bybit Spot mit wenigen, sehr liquiden Coins nach festen, getesteten Regeln
handelt, nur läuft, wenn du ihn startest, und harte Verlustgrenzen im Code hat.

Realistische Erwartung: Mit 50 € sind die möglichen Gewinne sehr klein
(ein guter Trade bringt eher Cent als Euro). Der eigentliche Wert ist,
ein sauberes, sicheres System zu lernen und zu testen.

## 2. Rahmen (Setup)

| Punkt | Wert | Kurz erklärt |
|---|---|---|
| Börse | Bybit | Erst Testnet (Spielgeld), später echtes Konto |
| Markt | **Spot** | Du kaufst echte Coins. Kein Hebel, keine Futures, keine Leerverkäufe |
| Handelspaare | **BTC/USDT, ETH/USDT, SOL/USDT** (Vorschlag) | Gehandelt gegen den Dollar-Stablecoin USDT. Liste ist einstellbar, siehe 2.2 |
| Startkapital | **50 €** (ca. 50–55 USDT) | Totalverlust ist akzeptiert |
| Risiko pro Trade | **2 %** (ca. 1 USDT) | So viel darf ein einzelner Trade höchstens kosten, wenn der Stop greift |
| Tagesverlust-Grenze | **5 %** (ca. 2,50 USDT) | Wird sie erreicht: keine neuen Trades bis zum nächsten Tag |
| Maximaler Drawdown | **15 %** (ca. 7,50 USDT) | Fällt das Konto 15 % unter seinen Höchststand: Bot stoppt komplett |
| Kerzen | 1 Stunde (Vorschlag) | Eine Entscheidung pro Stunde und Coin, nicht hektisch |

Die Werte 2 % / 5 % / 15 % sind Vorschläge. Du kannst sie ändern, solange der Bot aus ist.

### 2.1 Was 50 € praktisch bedeuten

* **Mindestgrößen:** Bybit verlangt pro Spot-Order einen Mindestwert (nach unserem Stand
  etwa 1 bis 5 USDT, je nach Paar). Der Bot liest die echten Werte beim Start über die
  Bybit-Schnittstelle aus und lehnt Orders darunter ab. Das prüfen wir in Phase 2 genau.
* **Gebühren:** Standard-Spotgebühr bei Bybit ist ca. 0,1 % pro Seite, also ca. 0,2 % für
  Kauf und Verkauf zusammen. Bei einem Trade über 20 USDT sind das ca. 0,04 USDT.
  Das klingt wenig, frisst aber bei kleinen Kursbewegungen einen großen Teil des Gewinns.
  Deshalb rechnet der Backtest Gebühren und Slippage immer mit ein.
* **Positionsgröße:** Bei 1 USDT Risiko und einem Stop 5 % unter dem Einstieg ergibt sich
  eine Position von ca. 20 USDT. Zusätzlich gilt: höchstens 50 % des Kontos in einer
  Position, höchstens 1 Position pro Coin, höchstens 2 offene Positionen gleichzeitig.

### 2.2 Welche Coins und warum

Die Coin-Liste steht in einer Einstellung (`SYMBOLS` in `.env` bzw. der Config) und
lässt sich ändern, solange der Bot aus ist. Mein Vorschlag für den Start:

| Coin | Warum |
|---|---|
| BTC | Größter, liquidester Markt. Kleine Spreads, wenig Slippage |
| ETH | Zweitgrößter Markt, ähnlich liquide |
| SOL | Sehr hohes Handelsvolumen, bewegt sich stärker als BTC/ETH. Mehr Chancen, aber auch mehr Risiko |

Warum nicht mehr? Mit 50 € passen nur etwa 2 Positionen gleichzeitig ins Konto.
Mehr Coins bringen dann kaum etwas, aber mehr Dinge, die schiefgehen können.
Kleine Coins ("Altcoins", Meme-Coins) haben breitere Spreads und springen stärker,
dadurch werden Stops öfter übersprungen. Weitere Kandidaten (z. B. XRP) nehme ich nur
auf, wenn sie im Backtest (Phase 2/3) nach Gebühren etwas bringen.

Regel für jeden Coin auf der Liste: ein Spot-Paar gegen USDT auf Bybit, hohes
Tagesvolumen, und die Mindest-Ordergröße muss zu unserer Positionsgröße passen.

## 3. Bedienung: An und Aus

Der Bot läuft **nie 24/7** und startet **nie von selbst neu**
(kein Autostart, kein Cronjob, kein Dienst im Hintergrund).

| Befehl | Was passiert |
|---|---|
| `python -m bot start` | Bot startet, prüft Keys, Limits und Verbindung, dann handelt er |
| `Strg + C` oder `python -m bot stop` | Bot stoppt. Er **fragt dich**: offene Positionen schließen oder behalten? |
| `python -m bot status` | Zeigt offene Positionen, Gewinn/Verlust heute, wie viel der Limits verbraucht ist |
| `python -m bot kill` | Not-Aus: keine neuen Orders mehr, sofort. Danach fragt er wie bei `stop` |

Später kann eine einfache Oberfläche mit Start/Stop-Knopf dazukommen. Das ist optional.

Wenn der Rechner ausgeht oder das Internet wegfällt, läuft nichts weiter.
Offene Positionen bleiben dann auf Bybit liegen. Deshalb setzt der Bot zu jeder Position
direkt eine **Stop-Loss-Order auf der Börse**, damit sie auch ohne laufenden Bot geschützt ist.

## 4. Architektur

```
                 du (Start / Stop / Status)
                          │
                    ┌─────▼─────┐
                    │  control  │  Befehle, Stop-Abfrage, Status-Anzeige
                    └─────┬─────┘
                          │ jede neue Kerze
   ┌──────────┐     ┌─────▼─────┐     ┌──────────┐     ┌───────────┐
   │   data   │────►│ strategy  │────►│   risk   │────►│ execution │──► Bybit
   │ Kerzen,  │     │ Score 0–10│     │ harte    │     │ Orders,   │
   │ Preise   │     │           │     │ Grenzen  │     │ Stops     │
   └──────────┘     └───────────┘     └──────────┘     └───────────┘
                                            │
                                      ┌─────▼─────┐
                                      │  journal  │  jeder Trade, jede Entscheidung
                                      └─────┬─────┘
                                      ┌─────▼─────┐
                                      │  report   │  Auswertung nach jeder Sitzung
                                      └───────────┘
```

Wichtig: **Jede Order muss durch `risk`.** Es gibt im Code keinen Weg an der
Risikoprüfung vorbei.

### 4.1 Module

| Modul | Aufgabe |
|---|---|
| `bot/config.py` | Liest Einstellungen und Keys aus `.env`. Keys werden nie geloggt |
| `bot/data/` | Holt Kerzen von Bybit (öffentliche Daten, ohne Key) und speichert sie lokal |
| `bot/backtest/` | Spielt die Strategie auf alten Daten durch, mit Gebühren und Slippage |
| `bot/strategy/` | Feste Regeln, die pro Kerze einen Score von 0 bis 10 berechnen |
| `bot/risk/` | Harte Limits, Positionsgröße, Kill Switch, Krisen-Erkennung |
| `bot/execution/` | Spricht mit Bybit: Orders senden, Stops setzen. Testnet oder live |
| `bot/control/` | Die Befehle `start`, `stop`, `status`, `kill` |
| `bot/journal/` | Schreibt jeden Trade und jede Entscheidung in eine lokale Datei |
| `bot/report/` | Erstellt nach jeder Sitzung den Bericht |
| `tests/` | Automatische Tests für alles oben |

### 4.2 Technik

* Python 3.11 oder neuer
* `pybit` (offizielle Bybit-Bibliothek) für die Verbindung
* `pandas` für Kursdaten, `pytest` für Tests
* Lokale Dateien (CSV/SQLite) statt einer Datenbank auf einem Server
* **Kein KI-Modell in der Live-Entscheidung.** Die Entscheidungen kommen nur aus festen Regeln.

## 5. Strategie (Grundgerüst, Details in Phase 3)

* Bei jeder abgeschlossenen Kerze berechnet der Bot einen **Signal-Score von 0 bis 10**.
* Gehandelt wird **nur ab Score 7**.
* Nur Long (kaufen und später verkaufen), weil Spot kein Leerverkaufen erlaubt.
* Erste Idee für die Bausteine des Scores (wird in Phase 3 getestet, nicht geraten):
  * Trend (z. B. Preis über gleitendem Durchschnitt)
  * Momentum (z. B. RSI)
  * Volumen im Vergleich zum Durchschnitt
  * Volatilität (zu ruhig oder zu wild gibt Abzug)
* Jeder Trade hat **vorher** feste Ausstiegspunkte: Stop-Loss und Ziel.
* **Positionsgröße:** Fractional Kelly, höchstens ein Viertel Kelly und höchstens 2 % Risiko.
  Solange zu wenige Trades vorliegen, um Kelly sinnvoll zu schätzen, gilt einfach
  die kleinere feste Größe.

## 6. Risiko-Schicht (harte Grenzen im Code)

Diese Grenzen stehen im Code und lassen sich zur Laufzeit **nicht** überschreiben,
auch nicht durch die Strategie:

1. **Kill Switch** wird **vor jeder einzelnen Order** geprüft.
2. **Max. Risiko pro Trade:** 2 % des Kontos.
3. **Max. Positionsgröße:** 50 % des Kontos, 1 Position pro Coin, max. 2 Positionen gleichzeitig.
4. **Tagesverlust 5 %:** keine neuen Trades bis 00:00 UTC.
5. **Drawdown 15 %:** Bot stoppt komplett und startet erst wieder, wenn du ihn
   bewusst zurücksetzt.
6. **Krisenmodus:** Bei extremer Volatilität (z. B. Kerze bewegt sich mehr als das
   Dreifache der üblichen Schwankung, Schwelle wird im Backtest festgelegt)
   keine neuen Trades, Meldung an dich.
7. **Plausibilitätsprüfung:** Order unter der Bybit-Mindestgröße, ungültiger Preis,
   fehlende Kontodaten: Order wird abgelehnt, nicht "irgendwie" ausgeführt.
8. **Keys:** nur aus `.env`, nur Rechte "Lesen" und "Trade", Abhebungen aus.
   Der Bot prüft beim Start, ob er auf Testnet läuft, solange Live nicht freigegeben ist.

Jede Grenze bekommt in Phase 3 eigene Tests, die zeigen, dass sie wirklich greift.

## 7. Phasen und Freigaben

Nach jeder Phase halte ich an und warte auf dein OK.

| Phase | Inhalt | Geld im Spiel |
|---|---|---|
| **1** | Diese Spezifikation | keins |
| 2 | Kursdaten holen, Backtest-Engine mit Gebühren und Slippage | keins |
| 3 | Strategie und Risiko-Schicht, voll getestet | keins |
| 4 | Paper-Trading auf testnet.bybit.com | Spielgeld |
| 5 | Live, klein starten, nur nach deinem ausdrücklichen OK | echte 50 € |

Ein Hinweis zur Technik: Meine Cloud-Umgebung kann Bybit gerade nicht direkt
erreichen. Kursdaten und Tests gegen Bybit laufen deshalb auf deinem Rechner.
Das passt ohnehin, weil der Bot später auch dort läuft.

## 8. Auswertung nach jeder Sitzung

Nach jedem Stop schreibt der Bot einen kurzen Bericht in `reports/`:

* alle Trades mit Ein- und Ausstieg, Gewinn/Verlust
* verpasste Signale (Score ab 7, aber von der Risiko-Schicht blockiert, mit Grund)
* bezahlte Gebühren
* Trefferquote
* **Kalibrierung (Brier-Score):** Passt die vorhergesagte Gewinnchance zum echten Ergebnis?
  (0 = perfekt, 0,25 = so gut wie Münzwurf)

Der Bericht darf **Regeländerungen nur vorschlagen**. Eine Änderung geht erst live,
nachdem sie einen Backtest bestanden hat und du zugestimmt hast.

## 9. Nicht Teil des Bots

* Die **Markt-Recherche** (Marktlage, Kandidaten mit These und Gegenargumenten)
  ist ein separates Dokument und steuert den Bot nicht.
* Keine Hebelprodukte, keine Futures, keine Coins außerhalb der freigegebenen Liste.
* Keine fremden Tools wie "Agenkit" oder "Jev", solange sie nicht geprüft sind.

## 10. WAS KÖNNTE ICH FALSCH EINSCHÄTZEN?

* **Es gibt vielleicht keinen echten Vorteil ("Edge").** Viele einfache Regeln sehen im
  Backtest gut aus und verlieren live. Ob nach Gebühren und Slippage etwas übrig bleibt,
  zeigt erst Phase 2 und 3. Wenn nicht, sage ich dir das ehrlich, statt weiterzubauen.
* **50 € sind knapp.** Gebühren und Mindestgrößen wiegen bei so kleinem Kapital schwer.
  Möglicherweise passen nur sehr wenige Trades gleichzeitig ins Konto.
* **Die Mindest-Ordergrößen und Gebühren** habe ich nicht live bei Bybit geprüft
  (siehe 2.1). Das hole ich in Phase 2 nach.
* **Testnet ist nicht die echte Börse.** Preise und Füllungen im Testnet können anders sein.
* **Bot aus = keine Überwachung.** Darum der Stop-Loss direkt auf der Börse. Ein großer
  Kurssprung kann trotzdem über den Stop hinweggehen.
* **Ist eine harte Grenze einem Modell überlassen?** Nein. Alle Grenzen in Abschnitt 6
  stehen fest im Code, ohne KI dazwischen.
