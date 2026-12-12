"""Language detection, intent detection and entity extraction (rule-based, no LLM needed)."""

import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.repositories import records as rec_repo
from app.services.market import crop_master, regions

LANGS = ("en", "kn", "hi", "mr", "te", "ta", "ml")
_SCRIPTS = (
    ("kn", 0x0C80, 0x0CFF),
    ("te", 0x0C00, 0x0C7F),
    ("ta", 0x0B80, 0x0BFF),
    ("ml", 0x0D00, 0x0D7F),
    ("hi", 0x0900, 0x097F),
)
_MARATHI_MARKERS = ("आहे", "काय", "किती", "कांदा", "मध्ये", "माझ्या", "बाजार समिती", "होईल", "सांगा")


def detect_language(text: str, ui_lang: str = "en") -> str:
    counts: dict[str, int] = {}
    for ch in text:
        cp = ord(ch)
        for lang, lo, hi in _SCRIPTS:
            if lo <= cp <= hi:
                counts[lang] = counts.get(lang, 0) + 1
    if not counts:
        return "en" if re.search(r"[a-zA-Z]", text) else (ui_lang if ui_lang in LANGS else "en")
    lang = max(counts, key=counts.get)
    if lang == "hi" and (ui_lang == "mr" or any(m in text for m in _MARATHI_MARKERS)):
        return "mr"
    return lang


# Keywords per intent in all supported languages (lower-case; substring match).
INTENT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "transport": (
        "transport",
        "freight",
        "lorry",
        "truck",
        "ಸಾಗಣೆ",
        "ಸಾರಿಗೆ",
        "ಲಾರಿ",
        "परिवहन",
        "ढुलाई",
        "भाड़ा",
        "वाहतूक",
        "भाडे",
        "రవాణా",
        "போக்குவரத்து",
        "ഗതാഗത",
        "കടത്ത്",
    ),
    "compare": (
        "compare",
        "comparison",
        " vs ",
        "versus",
        "ಹೋಲಿಸ",
        "ಹೋಲಿಕೆ",
        "तुलना",
        "తులన",
        "పోల్చ",
        "ஒப்பிடு",
        "ഒത്തുനോക്ക",
        "താരതമ്യ",
    ),
    "best_market": (
        "best market",
        "where to sell",
        "where should i sell",
        "net revenue",
        "best mandi",
        "most profit",
        "ಉತ್ತಮ ಮಾರುಕಟ್ಟೆ",
        "ಎಲ್ಲಿ ಮಾರ",
        "ಲಾಭ",
        "सबसे अच्छा",
        "कहाँ बेच",
        "कहां बेच",
        "मुनाफा",
        "शुद्ध आय",
        "कुठे विक",
        "सर्वोत्तम",
        "నికర",
        "ఎక్కడ అమ్మ",
        "లాభం",
        "உத்தம",
        "எங்கே விற்",
        "லாபம்",
        "நிகர",
        "എവിടെ വിൽ",
        "ലാഭ",
        "മികച്ച",
    ),
    "forecast": (
        "forecast",
        "predict",
        "increase",
        "go up",
        "rise",
        "will the price",
        "next week",
        "next few days",
        "expected price",
        "future",
        "ಏರುತ್ತ",
        "ಮುನ್ಸೂಚನೆ",
        "ಮುಂದಿನ",
        "ಹೆಚ್ಚಾಗ",
        "बढ़ेग",
        "बढेग",
        "अनुमान",
        "पूर्वानुमान",
        "आने वाले",
        "वाढेल",
        "अंदाज",
        "పెరుగు",
        "అంచనా",
        "రాబోయే",
        "உயரும",
        "முன்னறிவி",
        "கணிப்பு",
        "അടുത്ത",
        "കൂടുമോ",
        "പ്രവചന",
    ),
    "excess_supply": (
        "excess",
        "surplus",
        "oversupply",
        "glut",
        "too much",
        "ಅಧಿಕ ಪೂರೈಕೆ",
        "ಹೆಚ್ಚುವರಿ",
        "ಅತಿಯಾದ",
        "अधिक आवक",
        "ज्यादा आवक",
        "अतिरिक्त",
        "अधिशेष",
        "जास्त आवक",
        "అధిక సరఫరా",
        "మిగులు",
        "அதிக வரத்து",
        "உபரி",
        "അധിക വരവ്",
        "മിച്ച",
    ),
    "arrivals": (
        "arrival",
        "arrivals",
        "supply",
        "how much is coming",
        "ಆವಕ",
        "ಪೂರೈಕೆ",
        "आवक",
        "आपूर्ति",
        "పరిమాణం",
        "రాక",
        "సరఫరా",
        "வரத்து",
        "வழங்கல்",
        "വരവ്",
        "ലഭ്യത",
    ),
    "explain_alert": (
        "alert",
        "warning",
        "explain",
        "why",
        "what does",
        "ಎಚ್ಚರಿಕೆ",
        "ವಿವರಿಸ",
        "ಯಾಕೆ",
        "ಏಕೆ",
        "चेतावनी",
        "समझा",
        "क्यों",
        "इशारा",
        "హెచ్చరిక",
        "వివరించ",
        "ఎందుకు",
        "எச்சரிக்கை",
        "விளக்க",
        "ஏன்",
        "മുന്നറിയിപ്പ്",
        "വിശദീകരി",
        "എന്തുകൊണ്ട്",
    ),
    "report": (
        "report",
        "summary",
        "overview",
        "situation",
        "ವರದಿ",
        "ಸಾರಾಂಶ",
        "रिपोर्ट",
        "सारांश",
        "स्थिति",
        "अहवाल",
        "నివేదిక",
        "సారాంశం",
        "அறிக்கை",
        "சுருக்கம்",
        "റിപ്പോർട്ട്",
        "സംഗ്രഹം",
    ),
    "price": (
        "price",
        "rate",
        "cost",
        "today",
        "how much",
        "ಬೆಲೆ",
        "ದರ",
        "ಇಂದಿನ",
        "भाव",
        "कीमत",
        "दाम",
        "रेट",
        "आज",
        "दर",
        "ధర",
        "రేటు",
        "ఈరోజు",
        "விலை",
        "இன்று",
        "വില",
        "ഇന്നത്തെ",
        "നിരക്ക്",
    ),
    "help": (
        "help",
        "hello",
        "hi ",
        "namaste",
        "ನಮಸ್ಕಾರ",
        "ಸಹಾಯ",
        "नमस्ते",
        "मदद",
        "नमस्कार",
        "मदत",
        "నమస్కారం",
        "సహాయం",
        "வணக்கம்",
        "உதவி",
        "നമസ്കാരം",
        "സഹായ",
    ),
}
# Checked in this order: more specific intents first.
INTENT_ORDER = (
    "transport",
    "compare",
    "best_market",
    "forecast",
    "excess_supply",
    "arrivals",
    "explain_alert",
    "report",
    "price",
    "help",
)

_QTY_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:quintals?|qtl|q\b|ಕ್ವಿಂಟಾಲ್|ಕ್ವಿಂಟಲ್|क्विंटल|క్వింటా|குவிண்டால்|ക്വിന്റൽ)", re.I)
_KM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:km|kms|kilomet|ಕಿ\.?ಮೀ|किमी|कि\.मी|కి\.మీ|கி\.மீ|കി\.മീ)", re.I)
_TONNE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:tonnes?|tons?|ಟನ್|टन|టన్|டன்|ടൺ)", re.I)


@dataclass
class Parsed:
    lang: str
    intent: str
    crop_id: str | None = None
    market_keys: list[str] = field(default_factory=list)
    state_code: str | None = None
    district: str | None = None
    quantity_qtl: float | None = None
    distance_km: float | None = None
    raw: str = ""

    def as_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


def detect_intent(text: str) -> str:
    t = f" {text.lower()} "
    for intent in INTENT_ORDER:
        if any(k in t for k in INTENT_KEYWORDS[intent]):
            return intent
    return "unknown"


def _find_crop(db: Session, text: str) -> str | None:
    norm = crop_master.norm(text)
    words = norm.split()
    # Longest n-grams first so "green gram" beats "gram".
    for n in (4, 3, 2, 1):
        for i in range(len(words) - n + 1):
            phrase = " ".join(words[i : i + n])
            if len(phrase) < 3:
                continue
            cid = crop_master.match(db, phrase)
            if cid and crop_master.norm(phrase) in {crop_master.norm(x) for x in _crop_names(db, cid)}:
                return cid
    # Indic words with suffixes (e.g. "ಟೊಮೇಟೊದ", "प्याज़ का"): prefix match on names of 3+ letters.
    for c in crop_master.all_crops(db):
        for name in [*c["names"].values(), *c["aliases"]]:
            n = crop_master.norm(name)
            if len(n) >= 3 and any(w.startswith(n) for w in words):
                return c["id"]
    return None


def _crop_names(db: Session, cid: str) -> list[str]:
    c = crop_master.get(db, cid) or {}
    return [cid.replace("_", " "), *c.get("names", {}).values(), *c.get("aliases", [])]


def parse(db: Session, text: str, ui_lang: str, context: dict[str, Any]) -> Parsed:
    p = Parsed(lang=detect_language(text, ui_lang), intent=detect_intent(text), raw=text)
    named_crop = _find_crop(db, text)
    p.crop_id = named_crop or context.get("crop_id")
    crop_changed = named_crop is not None and named_crop != context.get("crop_id")
    low = text.lower()
    norm = " ".join(re.sub(r"[?!।॥:;\"'“”‘’]", " ", crop_master.norm(text)).split())
    # Markets mentioned by name (directory names, 4+ letters, any word of the name).
    found: list[str] = []
    for m in rec_repo.mandis(db, limit=5000):
        names = {crop_master.norm(m.name)} | {
            crop_master.norm(w) for w in re.split(r"[(),]", m.name) if len(w.strip()) >= 4
        }
        if any(len(n) >= 4 and f" {n} " in f" {norm} " for n in names) and m.key not in found:
            found.append(m.key)
    p.market_keys = found or (
        [context["market_key"]] if context.get("market_key") and not crop_changed else []
    )
    for r in regions.regions():
        if any(crop_master.norm(n) in norm for n in (r["name"], *r["aliases"]) if len(n) > 3):
            p.state_code = r["code"]
            break
    explicit_state = p.state_code is not None
    p.state_code = p.state_code or context.get("state_code")
    for code, d, _n in rec_repo.districts(db):
        if len(d) >= 4 and f" {crop_master.norm(d)} " in f" {norm} ":
            p.district = d
            p.state_code = code or p.state_code
            break
    if p.district is None and not explicit_state:
        p.district = context.get("district")
    if explicit_state and not found:
        p.market_keys = []  # a newly named state replaces the previously discussed mandi
    if found:  # a named mandi defines the area
        m = rec_repo.mandi(db, found[0])
        if m is not None:
            p.state_code, p.district = m.state_code, m.district
    if (q := _QTY_RE.search(low)) is not None:
        p.quantity_qtl = float(q.group(1))
    elif (t := _TONNE_RE.search(low)) is not None:
        p.quantity_qtl = float(t.group(1)) * 10
    if (k := _KM_RE.search(low)) is not None:
        p.distance_km = float(k.group(1))
    return p
