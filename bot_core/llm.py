"""Gemini-Anbindung: Modelle der Reihe nach, weil Gemini öfter überlastet ist (503).
Prompts und Antwort-Schemas bleiben Domäne des jeweiligen Bots."""
import asyncio
import logging
import time
from typing import Any, Callable

from google.genai import types

log = logging.getLogger(__name__)

ATTEMPT_SECONDS = 15  # danach kommt das nächste Modell dran
TOTAL_SECONDS = 60
ROUNDS = 2
PAUSE_SECONDS = 3


async def generate_with_fallback(
    client, models: tuple[str, ...], contents, parse: Callable[[str], Any], *,
    system_instruction: str | None = None, **config,
) -> Any:
    """Geht die Modelle der Reihe nach durch und gibt das geparste Ergebnis zurück."""
    settings = types.GenerateContentConfig(system_instruction=system_instruction, **config)
    error: Exception | None = None
    async with asyncio.timeout(TOTAL_SECONDS):
        for round_ in range(ROUNDS):
            if round_:
                await asyncio.sleep(PAUSE_SECONDS)
            for model in models:
                attempt = time.monotonic()
                try:
                    response = await asyncio.wait_for(
                        client.aio.models.generate_content(
                            model=model, contents=contents, config=settings
                        ),
                        ATTEMPT_SECONDS,
                    )
                    log.info("%s: %.1fs", model, time.monotonic() - attempt)
                    return parse((response.text or "").strip())
                except Exception as exc:
                    log.warning("%s: %s %.120s (%.1fs)", model, type(exc).__name__, exc,
                                time.monotonic() - attempt)
                    error = exc
    raise error or RuntimeError("Kein Modell eingetragen")


def parse_text(text: str) -> str:
    if not text:
        raise ValueError("Leere Antwort vom Modell")
    return text
