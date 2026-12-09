from __future__ import annotations

from typing import Optional
from vaniread.languages import get_language_spec
from vaniread.schemas import Passage


_RAW_PASSAGES = [
    {
        "id": "g2-market-morning",
        "language": "en",
        "title": "Morning at the Village Market",
        "grade_label": "English · Foundational Tier A (Early Reader)",
        "text": (
            "Maya walked down the narrow lane with her yellow basket. "
            "At the corner stall, fresh mangoes shone bright in the morning sun. "
            "She counted three coins carefully, picked two sweet fruits, and smiled at the farmer. "
            "A small brown puppy trotted beside her all the way home."
        ),
    },
    {
        "id": "g3-banyan-river",
        "language": "en",
        "title": "The Old Banyan by the River",
        "grade_label": "English · Foundational Tier B (Bridge Reader)",
        "text": (
            "Near the quiet bend of the river stood an ancient banyan tree. "
            "Every afternoon, children gathered beneath its cool shade to share stories and draw maps in the soft sand. "
            "When sudden monsoon clouds drifted across the valley, tiny paper boats raced along the silver puddles beside the winding path."
        ),
    },
    {
        "id": "g4-library-lantern",
        "language": "en",
        "title": "The Traveling Book Cart",
        "grade_label": "English · Foundational Tier C (Fluent Comprehension)",
        "text": (
            "Every Tuesday evening, Uncle Kabir pushed his wooden book cart past the busy railway crossing. "
            "Though the shelves carried fewer than forty worn volumes, curious readers waited eagerly with lanterns lit. "
            "Whoever finished a chapter could trade it for an adventure, a science riddle, or a poem about distant stars."
        ),
    },
    {
        "id": "hi-morning-tea",
        "language": "hi",
        "title": "सुबह की चाय और अखबार (Morning Chai)",
        "grade_label": "हिन्दी (Hindi) · Everyday Practice",
        "text": (
            "सुबह की ठंडी हवा में दादाजी ने गरम चाय बनाई। "
            "मेज पर ताजे फल और एक छोटा अखबार रखा था। "
            "मीरा ने खिड़की खोली, नीले आसमान की ओर देखा, और मुस्कुराकर अपना पाठ पढ़ना शुरू किया।"
        ),
        "transliteration": (
            "Subah ki thandi hawa mein dadaji ne garam chai banayi. "
            "Mej par taaje phal aur ek chhota akhbar rakha tha. "
            "Meera ne khidki kholi, neele aasman ki or dekha, aur muskurakar apna paath padhna shuru kiya."
        ),
        "english_gloss": (
            "In the cool morning breeze, grandfather made hot tea. Fresh fruit and a small newspaper lay on the table. "
            "Meera opened the window, looked at the blue sky, and smiled as she began reading her lesson."
        ),
    },
    {
        "id": "te-hyderabad-rain",
        "language": "te",
        "title": "హైదరాబాద్ వర్షం (Rain in Hyderabad)",
        "grade_label": "తెలుగు (Telugu) · Everyday Practice",
        "text": (
            "సాయంత్రం చల్లని గాలి వీచింది. ఆకాశంలో నల్లని మేఘాలు కమ్ముకున్నాయి. "
            "చిన్న పిల్లలు కాగితపు పడవలు చేసి నీటిలో వదిలారు. "
            "వేడి టీ తాగుతూ అందరూ కిటికీ దగ్గర కూర్చుని మాట్లాడుకున్నారు."
        ),
        "transliteration": (
            "Saayantram challani gaali veechindi. Aakaashamlo nallani meghaalu kammukunnaayi. "
            "Chinna pillalu kaagitapu padavalu chesi neetilo vadilaaru. "
            "Vedi tea taaguthoo andaru kitikee daggara koorchuni maatlaadukunnaaru."
        ),
        "english_gloss": (
            "A cool evening breeze blew and dark clouds gathered in the sky. "
            "Young children made paper boats and floated them in the water, while everyone sat by the window chatting over hot tea."
        ),
    },
    {
        "id": "es-plaza-morning",
        "language": "es",
        "title": "Mañana en la Plaza (Morning at the Plaza)",
        "grade_label": "Español (Spanish) · A2 Learner",
        "text": (
            "Cada mañana, Lucía camina por la plaza tranquila antes de abrir su librería. "
            "¿Cuántos libros nuevos llegaron hoy en la caja azul? "
            "Ella saluda al panadero, compra dos naranjas dulces y escribe una nota clara para sus estudiantes."
        ),
        "english_gloss": (
            "Every morning, Lucia walks through the quiet plaza before opening her bookshop. "
            "How many new books arrived today in the blue box? She greets the baker, buys two sweet oranges, and writes a clear note for her students."
        ),
    },
    {
        "id": "fr-bakery-walk",
        "language": "fr",
        "title": "À la Boulangerie du Coin (Corner Bakery)",
        "grade_label": "Français (French) · A2 Learner",
        "text": (
            "Sous le soleil d'été, Paul traverse la petite rue avec son sac en toile. "
            "Il demande poliment une baguette chaude et deux croissants dorés. "
            "Ensuite, il écoute la radio française pendant qu'il prépare son café du matin."
        ),
        "english_gloss": (
            "Under the summer sun, Paul crosses the small street with his canvas bag. "
            "He politely asks for a warm baguette and two golden croissants, then listens to French radio while making his morning coffee."
        ),
    },
    {
        "id": "de-spring-train",
        "language": "de",
        "title": "Der Zug am Morgen (Morning Train)",
        "grade_label": "Deutsch (German) · A2 Learner",
        "text": (
            "Am frühen Morgen wartet Lukas ruhig auf den grünen Zug am Gleis drei. "
            "Er liest eine kurze Geschichte laut vor, damit seine Aussprache jeden Tag klarer wird. "
            "Pünktlich um acht Uhr fährt der Zug über die lange Brücke ins Zentrum."
        ),
        "english_gloss": (
            "Early in the morning, Lukas waits calmly for the green train at platform three. "
            "He reads a short story aloud so his pronunciation grows clearer every day. Promptly at eight, the train crosses the long bridge into downtown."
        ),
    },
]

PASSAGES: dict[str, Passage] = {}
for item in _RAW_PASSAGES:
    spec = get_language_spec(item["language"])
    wc = len(item["text"].split())
    PASSAGES[item["id"]] = Passage(
        id=item["id"],
        title=item["title"],
        language=spec.code,
        language_name=spec.name,
        scribe_code=spec.scribe_code,
        grade_label=item["grade_label"],
        word_count=wc,
        text=item["text"],
        transliteration=item.get("transliteration"),
        english_gloss=item.get("english_gloss"),
    )


def list_passages(language: Optional[str] = None) -> list[Passage]:
    """Return curated speech-practice passages, optionally filtered by language code."""
    items = list(PASSAGES.values())
    if language and language.lower() not in ("all", "auto"):
        code = get_language_spec(language).code
        return [p for p in items if p.language == code]
    return items


def get_passage(passage_id: str) -> Optional[Passage]:
    """Look up a curated passage by ID."""
    return PASSAGES.get(passage_id)
