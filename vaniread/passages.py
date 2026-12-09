from __future__ import annotations

from typing import Optional
from vaniread.schemas import Passage


_RAW_PASSAGES = [
    {
        "id": "g2-market-morning",
        "title": "Morning at the Village Market",
        "grade_label": "Foundational Tier A (Early Reader)",
        "text": (
            "Maya walked down the narrow lane with her yellow basket. "
            "At the corner stall, fresh mangoes shone bright in the morning sun. "
            "She counted three coins carefully, picked two sweet fruits, and smiled at the farmer. "
            "A small brown puppy trotted beside her all the way home."
        ),
    },
    {
        "id": "g3-banyan-river",
        "title": "The Old Banyan by the River",
        "grade_label": "Foundational Tier B (Bridge Reader)",
        "text": (
            "Near the quiet bend of the river stood an ancient banyan tree. "
            "Every afternoon, children gathered beneath its cool shade to share stories and draw maps in the soft sand. "
            "When sudden monsoon clouds drifted across the valley, tiny paper boats raced along the silver puddles beside the winding path."
        ),
    },
    {
        "id": "g4-library-lantern",
        "title": "The Traveling Book Cart",
        "grade_label": "Foundational Tier C (Fluent Comprehension)",
        "text": (
            "Every Tuesday evening, Uncle Kabir pushed his wooden book cart past the busy railway crossing. "
            "Though the shelves carried fewer than forty worn volumes, curious readers waited eagerly with lanterns lit. "
            "Whoever finished a chapter could trade it for an adventure, a science riddle, or a poem about distant stars."
        ),
    },
]

PASSAGES: dict[str, Passage] = {}
for item in _RAW_PASSAGES:
    wc = len(item["text"].split())
    PASSAGES[item["id"]] = Passage(
        id=item["id"],
        title=item["title"],
        grade_label=item["grade_label"],
        word_count=wc,
        text=item["text"],
    )


def list_passages() -> list[Passage]:
    """Return curated English passages in display order."""
    return list(PASSAGES.values())


def get_passage(passage_id: str) -> Optional[Passage]:
    """Look up a curated passage by ID."""
    return PASSAGES.get(passage_id)
