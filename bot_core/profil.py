"""Was der Bot über den Nutzer weiß, und welches Thema gerade dran ist.

Fakten kennt das Modell immer. Von den Themen bekommt es pro Nachricht höchstens
eines vorgeschlagen, sonst reitet es auf dem immer gleichen herum.
"""
import json
import random

HOOK_CHANCE = 0.6  # sonst Nachricht ganz ohne persönlichen Aufhänger


def describe_profile(db, rng=random) -> str:
    rows = db.profile()
    if not rows:
        return ""
    lines = [r["text"] for r in rows if r["kind"] == "fakt"]
    topics = [r for r in rows if r["kind"] == "thema"]
    if topics and rng.random() < HOOK_CHANCE:
        used = json.loads(db.get("topics_used") or "[]")
        fresh = [t for t in topics if t["id"] not in used] or topics
        topic = rng.choice(fresh)
        # Erst wieder, wenn gut die Hälfte der anderen Themen dran war.
        keep = len(topics) * 2 // 3
        db.set("topics_used", json.dumps(([*used, topic["id"]])[-keep:] if keep else []))
        lines.append(f"Möglicher Aufhänger, nur falls er wirklich passt: {topic['text']}")
    else:
        lines.append("Diesmal ohne Hobby oder Sporterfolg als Aufhänger, bleib bei der Situation.")
    return "\n".join(lines)
