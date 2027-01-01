"""Konfiguration aus Umgebungsvariablen (Vorlage: .env.example des jeweiligen Bots)."""
import os


def env_list(name: str) -> tuple[str, ...]:
    return tuple(p.strip() for p in os.getenv(name, "").split(",") if p.strip())


def env_urls(name: str) -> tuple[str, ...]:
    urls = env_list(name)
    if any(not url.startswith("https://") for url in urls):  # Link nicht ausgeben, er ist geheim
        raise SystemExit(f"{name}: Jeder Link muss mit https:// beginnen.")
    return urls


def env_required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"{name} fehlt. Bitte in der .env eintragen (Vorlage: .env.example).")
    return value
