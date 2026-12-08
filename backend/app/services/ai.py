import json
import math
import re
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path


@lru_cache
def load_model():
    import joblib

    folder = Path(__file__).resolve().parents[2] / "ml" / "models"
    if json.loads((folder / "version.json").read_text())["scikit-learn"] != version(
        "scikit-learn"
    ):
        raise RuntimeError(
            "Classifier version mismatch. Install the pinned dependency or retrain."
        )
    return joblib.load(folder / "complaint_classifier.joblib")


CATEGORIES = {
    "Roads and potholes": ["pothole", "road", "street", "crater", "pavement"],
    "Garbage and sanitation": [
        "garbage",
        "trash",
        "waste",
        "rubbish",
        "dump",
        "sanitation",
    ],
    "Water supply": ["water", "leak", "pipe", "supply"],
    "Drainage": ["drain", "sewer", "flood", "blocked"],
    "Electricity and streetlights": [
        "light",
        "streetlight",
        "electricity",
        "wire",
        "power",
    ],
    "Traffic": ["traffic", "signal", "congestion"],
    "Pollution": ["pollution", "smoke", "noise"],
    "Public infrastructure": ["footpath", "bridge", "park", "bench"],
}
DEPARTMENTS = {
    "Roads and potholes": "Road Maintenance",
    "Garbage and sanitation": "Sanitation",
    "Water supply": "Water Supply",
    "Drainage": "Drainage",
    "Electricity and streetlights": "Electrical",
    "Traffic": "Traffic",
    "Pollution": "Environment",
    "Public infrastructure": "Public Works",
}
CRITICAL = [
    "collapse",
    "exposed wire",
    "electrocution",
    "injury",
    "trapped",
    "overflowing into homes",
    "fire",
]
HIGH = [
    "dangerous",
    "major leak",
    "blocked road",
    "school",
    "hospital",
    "no water",
    "open manhole",
]


def tokens(s):
    return {word.strip(".,!?।") for word in s.casefold().split() if word.strip(".,!?।")}


LOCAL_TERMS = {
    "Roads and potholes": ["potholes", "खड्डा", "खड्डे", "गड्ढा", "गड्ढे", "सड़क", "रस्ता"],
    "Garbage and sanitation": ["litter", "कचरा", "कूड़ा", "सफाई"],
    "Water supply": ["पाणी", "पानी", "पाइप", "नळ", "जलापूर्ति"],
    "Drainage": ["sewage", "manhole", "नाली", "नाला", "गटार", "सांडपाणी"],
    "Electricity and streetlights": [
        "streetlights",
        "वीज",
        "बिजली",
        "दिवाबत्ती",
        "स्ट्रीटलाइट",
    ],
    "Traffic": ["यातायात", "वाहतूक", "सिग्नल"],
    "Pollution": ["धुआँ", "धूर", "प्रदूषण"],
    "Public infrastructure": ["उद्यान", "पुल", "पूल", "फुटपाथ"],
}
SUBCATEGORIES = {
    "Roads and potholes": {"Pothole": ["pothole", "potholes", "खड्डा", "गड्ढा"]},
    "Drainage": {"Manhole": ["manhole"], "Blocked drain": ["blocked drain", "गटार"]},
    "Electricity and streetlights": {
        "Street lighting": ["streetlight", "streetlights", "स्ट्रीटलाइट"]
    },
    "Water supply": {
        "Leak": ["leak", "leaking", "गळती", "रिसाव"],
        "Interruption": ["no water"],
    },
    "Garbage and sanitation": {"Collection": ["collection", "pickup", "सफाई"]},
    "Traffic": {"Signal": ["signal", "सिग्नल"]},
    "Pollution": {"Air quality": ["smoke", "धूर", "धुआँ"]},
    "Public infrastructure": {"Footpath": ["footpath", "फुटपाथ"]},
}
TRIAGE_VERSION = "local-triage-v2"


def mentions(text, term):
    return (
        re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text, re.IGNORECASE)
        is not None
    )


def classify(text, category=None):
    score = None
    selected = "Other civic problems"
    source = "manual_review"
    reason = "No clear routing evidence. Department review requested."
    if category in CATEGORIES:
        selected, source, reason = (
            category,
            "citizen",
            "Category selected by the citizen.",
        )
    else:
        try:
            model = load_model()
            probabilities = model.predict_proba([text])[0]
            best = probabilities.argmax()
            score = round(float(probabilities[best]), 4)
            if score >= 0.65:
                selected, source, reason = (
                    str(model.classes_[best]),
                    "model",
                    "Synthetic English classifier suggestion.",
                )
        except (OSError, ValueError, RuntimeError, ImportError):
            pass
        if source == "manual_review":
            matches = {
                label: sum(mentions(text, term) for term in terms + LOCAL_TERMS[label])
                for label, terms in CATEGORIES.items()
            }
            highest = max(matches.values())
            winners = [label for label, count in matches.items() if count == highest]
            if highest and len(winners) == 1:
                selected, source, reason = (
                    winners[0],
                    "keyword",
                    "Matched wording to the local routing vocabulary.",
                )
    subcategory = next(
        (
            name
            for name, terms in SUBCATEGORIES.get(selected, {}).items()
            if any(mentions(text, term) for term in terms)
        ),
        None,
    )
    first_sentence = re.split(r"(?<=[.!?।])\s+|\n", text.strip(), maxsplit=1)[0]
    return {
        "category": selected,
        "department": DEPARTMENTS.get(selected, "Public Works"),
        "source": source,
        "model_version": TRIAGE_VERSION,
        "requires_review": True,
        "confidence": score if source == "model" else None,
        "model_top_score": score,
        "subcategory": subcategory,
        "summary": first_sentence[:300],
        "summary_method": "original text excerpt",
        "reason": reason,
    }


def priority(text, category, affected=1, duplicates=0):
    t = text.lower()
    level = (
        "Critical"
        if any(mentions(t, x) for x in [*CRITICAL, "आग", "जखमी", "घायल"])
        else "High"
        if any(mentions(t, x) for x in [*HIGH, "धोकादायक", "खतरनाक"]) or affected >= 50
        else "Medium"
        if category != "Other civic problems"
        else "Low"
    )
    hours = {"Critical": 4, "High": 24, "Medium": 72, "Low": 168}[level]
    return {
        "priority": level,
        "urgent": level in {"High", "Critical"},
        "sla_hours": hours,
        "reason": f"{level} suggestion based on safety keywords, category and reported impact ({affected} people); this is not an emergency assessment.",
    }


def similarity(a, b):
    x, y = tokens(a), tokens(b)
    return len(x & y) / math.sqrt(max(1, len(x) * len(y)))


def distance_km(lat, lon, other_lat, other_lon):
    dlat, dlon = math.radians(other_lat - lat), math.radians(other_lon - lon)
    arc = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat))
        * math.cos(math.radians(other_lat))
        * math.sin(dlon / 2) ** 2
    )
    return 12742 * math.asin(math.sqrt(min(1, arc)))


def detect_duplicates(text, category, lat, lon, items):
    out = []
    for c in items:
        score = similarity(text, c.description)
        if category == c.category:
            score = min(1, score + 0.15)
        if (
            lat is not None
            and lon is not None
            and c.latitude is not None
            and c.longitude is not None
        ):
            km = distance_km(lat, lon, c.latitude, c.longitude)
            score = min(1, score + (0.3 if km < 0.35 else 0))
        if score >= 0.27:
            out.append(
                {
                    "tracking_id": c.tracking_id,
                    "title": c.title,
                    "similarity": round(score, 2),
                }
            )
    return sorted(out, key=lambda x: x["similarity"], reverse=True)[:5]


FAQ = [
    (
        "track complaint",
        "Track a complaint from the citizen complaints page with your tracking ID.",
        "JanSetu demonstration guide; reviewed 2026-11-02.",
    ),
    (
        "birth certificate",
        "Birth registration and certificates are handled by the relevant municipal or state civil registration authority. Please confirm documents and application steps on your local authority website.",
        "Office of the Registrar General of India; verify current local process at https://crsorgi.gov.in/.",
    ),
    (
        "property tax",
        "Property tax payment is managed by your municipal corporation. Use the official corporation website for your city; JanSetu does not process payments.",
        "Relevant municipal corporation website; current city source not configured.",
    ),
    (
        "scheme",
        "Browse the scheme directory for demonstration entries and follow each official source link to confirm current eligibility.",
        "JanSetu demonstration guide; reviewed 2026-11-02.",
    ),
]


_LOCAL_FAQ = {
    "track complaint": (
        ("शिकायत", "तक्रार"),
        "अपनी शिकायतों की सूची में ट्रैकिंग आईडी खोलें। वहाँ विभाग और स्थिति का इतिहास मिलेगा।",
        "तक्रारींच्या यादीत ट्रॅकिंग आयडी उघडा. तेथे विभाग आणि स्थितीचा इतिहास पाहा.",
    ),
    "birth certificate": (
        ("जन्म प्रमाण", "जन्म दाखला"),
        "जन्म प्रमाणपत्र के लिए अपनी स्थानीय पंजीकरण संस्था से दस्तावेज़ और प्रक्रिया की पुष्टि करें।",
        "जन्म दाखल्यासाठी स्थानिक नोंदणी कार्यालयाकडून कागदपत्रे आणि प्रक्रिया तपासा.",
    ),
    "property tax": (
        ("संपत्ति कर", "मालमत्ता कर"),
        "संपत्ति कर के लिए अपने नगर निगम की आधिकारिक वेबसाइट देखें।",
        "मालमत्ता करासाठी आपल्या महानगरपालिकेचे अधिकृत संकेतस्थळ पाहा.",
    ),
    "scheme": (
        ("योजना",),
        "योजना सूची में उदाहरण देखें। पात्रता की पुष्टि संबंधित प्राधिकरण से करें।",
        "योजना यादीतील उदाहरणे पाहा. पात्रतेची खात्री संबंधित प्राधिकरणाकडून करा.",
    ),
}


def answer(query: str, language: str = "en") -> dict[str, str]:
    q = query.casefold()
    for topic, english, source in FAQ:
        keywords, hindi, marathi = _LOCAL_FAQ[topic]
        if all(word in q for word in topic.split()) or any(
            word in q for word in keywords
        ):
            return {
                "answer": {"en": english, "hi": hindi, "mr": marathi}[language],
                "source": source,
                "language": language,
            }
    fallback = {
        "en": "No matching answer in the local guide. Check with the relevant department.",
        "hi": "स्थानीय मार्गदर्शिका में उत्तर नहीं मिला। संबंधित विभाग से पूछें।",
        "mr": "स्थानिक मार्गदर्शिकेत उत्तर सापडले नाही. संबंधित विभागाकडे चौकशी करा.",
    }
    return {
        "answer": fallback[language],
        "source": "JanSetu local guide",
        "language": language,
    }
