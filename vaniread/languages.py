from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class LanguageSpec:
    code: str
    name: str
    native_name: str
    scribe_code: Optional[str]  # ISO 639-3 for ElevenLabs Scribe STT, or None for auto-detect
    tts_models: tuple[str, ...]
    insufficient_prompt: str
    fluent_prompt: str
    coach_intro: str
    coach_phrase_cue: str
    coach_outro: str
    has_curated_passages: bool = False


SUPPORTED_LANGUAGES: dict[str, LanguageSpec] = {
    "en": LanguageSpec(
        code="en",
        name="English",
        native_name="English",
        scribe_code="eng",
        tts_models=("eleven_flash_v2_5", "eleven_multilingual_v2"),
        insufficient_prompt=(
            "Nice try starting out! Please read a full sentence aloud steadily "
            "so I can listen closely and practice with you."
        ),
        fluent_prompt=(
            "Wonderful, steady reading! You read every word smoothly and clearly. "
            "Ready to try the next passage?"
        ),
        coach_intro="Great effort! Let's practice these tricky parts together slowly.",
        coach_phrase_cue='Listen closely and repeat after me: "{phrase}". ... "{phrase}".',
        coach_outro="You've got this!",
        has_curated_passages=True,
    ),
    "hi": LanguageSpec(
        code="hi",
        name="Hindi",
        native_name="हिन्दी",
        scribe_code="hin",
        tts_models=("eleven_flash_v2_5", "eleven_multilingual_v2"),
        insufficient_prompt="अच्छी शुरुआत है! कृपया पूरा वाक्य धीरे और साफ बोलें ताकि हम साथ में अभ्यास कर सकें।",
        fluent_prompt="बहुत बढ़िया! आपने हर शब्द बिल्कुल साफ और सही गति से पढ़ा। अगला अभ्यास शुरू करें?",
        coach_intro="बहुत अच्छा प्रयास! आइए इन शब्दों का धीरे-धीरे अभ्यास करते हैं।",
        coach_phrase_cue='ध्यान से सुनिए और मेरे बाद दोहराइए: "{phrase}"। ... "{phrase}"।',
        coach_outro="शाबाश, आप बहुत अच्छा कर रहे हैं!",
        has_curated_passages=True,
    ),
    "te": LanguageSpec(
        code="te",
        name="Telugu",
        native_name="తెలుగు",
        scribe_code="tel",
        tts_models=("eleven_v3", "eleven_multilingual_v2", "eleven_flash_v2_5"),
        insufficient_prompt="మంచి ప్రయత్నం! దయచేసి ఒక పూర్తి వాక్యాన్ని స్పష్టంగా చదవండి, నేను మీకు సహాయం చేస్తాను.",
        fluent_prompt="చాలా బాగా చదివారు! ప్రతి పదాన్ని స్పష్టంగా మరియు సరైన వేగంతో పలికారు.",
        coach_intro="చాలా మంచి ప్రయత్నం! ఈ పదాలను నెమ్మదిగా కలిసి అభ్యసిద్దాం.",
        coach_phrase_cue='శ్రద్ధగా విని నా తర్వాత చెప్పండి: "{phrase}". ... "{phrase}".',
        coach_outro="చాలా బాగుంది, ఇలాగే కొనసాగించండి!",
        has_curated_passages=True,
    ),
    "es": LanguageSpec(
        code="es",
        name="Spanish",
        native_name="Español",
        scribe_code="spa",
        tts_models=("eleven_flash_v2_5", "eleven_multilingual_v2"),
        insufficient_prompt=(
            "¡Buen comienzo! Por favor lee una oración completa en voz alta "
            "para practicar juntos la pronunciación."
        ),
        fluent_prompt="¡Excelente lectura! Pronunciaste cada palabra con claridad y buen ritmo.",
        coach_intro="¡Muy buen intento! Practiquemos estas frases poco a poco.",
        coach_phrase_cue='Escucha con atención y repite conmigo: "{phrase}". ... "{phrase}".',
        coach_outro="¡Lo estás haciendo genial!",
        has_curated_passages=True,
    ),
    "fr": LanguageSpec(
        code="fr",
        name="French",
        native_name="Français",
        scribe_code="fra",
        tts_models=("eleven_flash_v2_5", "eleven_multilingual_v2"),
        insufficient_prompt=(
            "Bon début ! Veuillez lire une phrase complète à voix haute "
            "afin que nous puissions pratiquer ensemble."
        ),
        fluent_prompt="Très belle lecture ! Chaque mot a été prononcé avec clarté et fluidité.",
        coach_intro="Bel effort ! Répétons ces passages difficiles calmement.",
        coach_phrase_cue='Écoutez attentivement et répétez après moi : « {phrase} ». ... « {phrase} ».',
        coach_outro="Vous progressez très bien !",
        has_curated_passages=True,
    ),
    "de": LanguageSpec(
        code="de",
        name="German",
        native_name="Deutsch",
        scribe_code="deu",
        tts_models=("eleven_flash_v2_5", "eleven_multilingual_v2"),
        insufficient_prompt=(
            "Guter Anfang! Bitte lies einen ganzen Satz laut vor, "
            "damit wir gemeinsam gezielt üben können."
        ),
        fluent_prompt="Wunderbar gelesen! Jedes Wort war klar, flüssig und im richtigen Tempo.",
        coach_intro="Guter Versuch! Lass uns diese schwierigen Stellen langsam zusammen üben.",
        coach_phrase_cue='Hör genau zu und sprich mir nach: „{phrase}“. ... „{phrase}“.',
        coach_outro="Das machst du großartig!",
        has_curated_passages=True,
    ),
    "pt": LanguageSpec(
        code="pt",
        name="Portuguese",
        native_name="Português",
        scribe_code="por",
        tts_models=("eleven_flash_v2_5", "eleven_multilingual_v2"),
        insufficient_prompt="Bom começo! Leia uma frase completa em voz alta para praticarmos juntos.",
        fluent_prompt="Ótima leitura! Você pronunciou cada palavra com clareza e ritmo firme.",
        coach_intro="Bom esforço! Vamos praticar essas partes com calma.",
        coach_phrase_cue='Ouça com atenção e repita comigo: "{phrase}". ... "{phrase}".',
        coach_outro="Você está indo muito bem!",
        has_curated_passages=False,
    ),
    "it": LanguageSpec(
        code="it",
        name="Italian",
        native_name="Italiano",
        scribe_code="ita",
        tts_models=("eleven_flash_v2_5", "eleven_multilingual_v2"),
        insufficient_prompt="Buon inizio! Leggi una frase completa ad alta voce per esercitarci insieme.",
        fluent_prompt="Ottima lettura! Hai pronunciato ogni parola con chiarezza e naturalezza.",
        coach_intro="Ottimo impegno! Esercitiamoci lentamente su queste frasi.",
        coach_phrase_cue='Ascolta attentamente e ripeti con me: "{phrase}". ... "{phrase}".',
        coach_outro="Stai andando benissimo!",
        has_curated_passages=False,
    ),
    "ta": LanguageSpec(
        code="ta",
        name="Tamil",
        native_name="தமிழ்",
        scribe_code="tam",
        tts_models=("eleven_v3", "eleven_multilingual_v2", "eleven_flash_v2_5"),
        insufficient_prompt="நல்ல முயற்சி! தயவுசெய்து ஒரு முழு வாக்கியத்தைத் தெளிவாக வாசியுங்கள்.",
        fluent_prompt="மிகவும் அருமை! ஒவ்வொரு சொல்லையும் தெளிவாகவும் சரியான வேகத்திலும் வாசித்தீர்கள்.",
        coach_intro="நல்ல முயற்சி! இந்தப் பகுதிகளை மெதுவாகச் சேர்ந்து பயிற்சி செய்வோம்.",
        coach_phrase_cue='கவனமாகக் கேட்டு என் பின்னால் சொல்லுங்கள்: "{phrase}". ... "{phrase}".',
        coach_outro="மிகச் சிறப்பாகச் செய்கிறீர்கள்!",
        has_curated_passages=False,
    ),
    "ar": LanguageSpec(
        code="ar",
        name="Arabic",
        native_name="العربية",
        scribe_code="ara",
        tts_models=("eleven_flash_v2_5", "eleven_multilingual_v2"),
        insufficient_prompt="بداية جيدة! يرجى قراءة جملة كاملة بصوت واضح لنتدرب معًا.",
        fluent_prompt="قراءة ممتازة! لقد نطقت كل كلمة بوضوح وتدفق جيد.",
        coach_intro="مجهود رائع! لنتدرب ببطء على هذه العبارات.",
        coach_phrase_cue='استمع جيدًا وردد معي: "{phrase}". ... "{phrase}".',
        coach_outro="أحسنت، استمر!",
        has_curated_passages=False,
    ),
    "auto": LanguageSpec(
        code="auto",
        name="Auto-Detect (Any of 99+ Languages)",
        native_name="Auto",
        scribe_code=None,
        tts_models=("eleven_multilingual_v2", "eleven_flash_v2_5"),
        insufficient_prompt=(
            "Nice try starting out! Please speak a full sentence aloud steadily "
            "so we can align your words and practice together."
        ),
        fluent_prompt="Great, steady pronunciation! Every expected word matched smoothly.",
        coach_intro="Let's practice these tricky phrases slowly together.",
        coach_phrase_cue='"{phrase}" ... "{phrase}".',
        coach_outro="Keep practicing!",
        has_curated_passages=False,
    ),
}


def get_language_spec(language: Optional[str]) -> LanguageSpec:
    """Resolve UI/API language tag (defaulting cleanly to 'en')."""
    if not language:
        return SUPPORTED_LANGUAGES["en"]
    key = language.strip().lower()
    if key in SUPPORTED_LANGUAGES:
        return SUPPORTED_LANGUAGES[key]
    for spec in SUPPORTED_LANGUAGES.values():
        if spec.scribe_code and spec.scribe_code == key:
            return spec
    return SUPPORTED_LANGUAGES["auto"]


def list_languages() -> list[dict]:
    """Serialize supported languages cleanly for frontend & API."""
    return [
        {
            "code": spec.code,
            "name": spec.name,
            "native_name": spec.native_name,
            "scribe_code": spec.scribe_code,
            "has_curated_passages": spec.has_curated_passages,
        }
        for spec in SUPPORTED_LANGUAGES.values()
    ]
