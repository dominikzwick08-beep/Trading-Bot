# Trading-Bot

Ein Krypto-Trading-Bot für Bybit Spot (Start-Vorschlag: BTC, ETH, SOL gegen USDT).
Er läuft nur, wenn du ihn startest, und hört auf, wenn du ihn stoppst.

Stand: **Phase 2 (Kursdaten und Backtest)**. Der Bot handelt noch nicht.
Plan: [docs/SPEC.md](docs/SPEC.md)

**Wichtig:** API-Keys gehören nur in eine lokale Datei `.env` (siehe `.env.example`),
nie ins Repo und nie in einen Chat. Für Phase 2 brauchst du gar keine Keys.

## Backtest auf deinem Mac ausprobieren

Einmalig im Terminal (im Ordner des Repos):

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Dann:

```
python -m bot fetch --days 365     # lädt 1 Jahr Stundenkerzen von Bybit (ohne Key)
python -m bot backtest             # rechnet die Platzhalter-Strategie durch
python -m pytest                   # prüft, ob alles richtig rechnet
```

Die Strategie in Phase 2 ist nur ein Platzhalter, um die Rechenmaschine zu prüfen.
Die echte Strategie kommt in Phase 3.
