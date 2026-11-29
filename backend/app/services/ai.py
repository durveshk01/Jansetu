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
    return set(re.findall(r"\w+", s.lower()))


def classify(text, category=None):
    if category in CATEGORIES:
        return {
            "category": category,
            "confidence": None,
            "department": DEPARTMENTS[category],
            "reason": "Citizen-selected category; official review required.",
        }
    model = load_model()
    probs = model.predict_proba([text])[0]
    best = (
        str(model.classes_[probs.argmax()]) if text.strip() else "Other civic problems"
    )
    return {
        "category": best,
        "confidence": round(float(max(probs)), 3),
        "department": DEPARTMENTS.get(best, "Public Works"),
        "reason": "Synthetic English TF-IDF baseline; official review required.",
    }


def priority(text, category, affected=1, duplicates=0):
    t = text.lower()
    level = (
        "Critical"
        if any(x in t for x in CRITICAL)
        else "High"
        if any(x in t for x in HIGH) or affected >= 50
        else "Medium"
        if category != "Other civic problems"
        else "Low"
    )
    hours = {"Critical": 4, "High": 24, "Medium": 72, "Low": 168}[level]
    return {
        "priority": level,
        "sla_hours": hours,
        "reason": f"{level} suggestion based on safety keywords, category and reported impact ({affected} people); this is not an emergency assessment.",
    }


def similarity(a, b):
    x, y = tokens(a), tokens(b)
    return len(x & y) / math.sqrt(max(1, len(x) * len(y)))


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
            d = math.sqrt((lat - c.latitude) ** 2 + (lon - c.longitude) ** 2)
            score = min(1, score + (0.3 if d < 0.003 else 0))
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
