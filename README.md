# bot-core

Geteilte Basis für Telegram-Bots im Stil des Abnehm-Coaches: domänenfreie
Bausteine, die mehrere Bots gemeinsam nutzen. Der Domänen-Code (Prompts,
Tabellen, Jobs, Handler) bleibt im jeweiligen Bot.

## Module

| Modul | Inhalt |
| --- | --- |
| `bot_core.config` | `env_list`, `env_urls`, `env_required` – Konfiguration aus Umgebungsvariablen |
| `bot_core.zeit` | Zeitzonen und Ortswechsel: `Trip`, `to_local`, `now_local`, `on_day`, `parse_trip` u. a. |
| `bot_core.feiertage` | Deutsche Feiertage (Weihnachten, Ostern, Neujahr) für Morgengrüße |
| `bot_core.wetter` | Open-Meteo-Client: Ortssuche und Wetterbeschreibung (CC BY 4.0) |
| `bot_core.db` | `CoreDatabase`: SQLite-Grundgerüst mit `meta`, `job_queue`, `history`, `sent` (Feedback), `profile`; Domänen erben davon und reichen eigenes Schema nach |
| `bot_core.llm` | `generate_with_fallback`: Gemini-Modelle der Reihe nach bei Überlast (503), plus `parse_text` |
| `bot_core.profil` | `describe_profile`: Fakten und rotierende Themen als Prompt-Kontext |

## Einbindung

In der `requirements.txt` des Bots – **an einem Versions-Tag pinnen**, nicht an
`main`:

```
bot-core @ git+https://github.com/niko-kindler/bot-core.git@v0.1.1
```

Hintergrund: Docker cached den pip-Layer solang die `requirements.txt`
unverändert ist. Ein beweglicher Verweis wie `@main` wird beim Build nicht
neu aufgelöst – der Bot liefbe still die alte Core-Version. Mit Tag ändert
sich die Zeile bei jedem Update, der Build zieht neu.

Lokale Entwicklung ohne Installation: `PYTHONPATH=../bot-core python -m pytest`
oder `pip install -e ../bot-core`.

## Synchron halten

Änderungen werden hier im Core-Repo committed, mit Versions-Tag versehen
(`git tag v0.1.2 && git push origin v0.1.2`) und gepusht; die Bots ziehen die
neue Version nach, indem sie den Tag in ihrer `requirements.txt` anheben.
Domänen-Änderungen betreffen nur den jeweiligen Bot.

Erste Nutzer: [abnehm-coach](https://github.com/niko-kindler/abnehmcoach),
familien-bot (in Planung).
