"""Fit the synthetic routing baseline with separate validation and test partitions."""

import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

import joblib
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[2]
LABELS = sorted(
    [
        "Roads and potholes",
        "Garbage and sanitation",
        "Water supply",
        "Drainage",
        "Electricity and streetlights",
        "Traffic",
        "Pollution",
        "Public infrastructure",
        "Other civic problems",
    ]
)


def main() -> None:
    source = ROOT / "ml/datasets/complaints.csv"
    with source.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    texts = [r["text"].strip() for r in rows]
    labels = [r["category"] for r in rows]
    normalized = [
        re.sub(r"[\W_]+", " ", unicodedata.normalize("NFKC", t).casefold()).strip()
        for t in texts
    ]
    if (
        not all(normalized)
        or len(set(normalized)) != len(rows)
        or set(labels) != set(LABELS)
    ):
        raise ValueError("Check blank, duplicate or incorrectly labelled training rows")
    pool, test, pool_y, test_y = train_test_split(
        texts, labels, stratify=labels, test_size=0.25, random_state=42
    )
    train, val, train_y, val_y = train_test_split(
        pool, pool_y, stratify=pool_y, test_size=18, random_state=17
    )
    candidates = {
        "word": TfidfVectorizer(ngram_range=(1, 2), strip_accents="unicode"),
        "character": TfidfVectorizer(
            analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True
        ),
    }
    models, scores = {}, {}
    for name, features in candidates.items():
        model = make_pipeline(
            features,
            LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42),
        )
        models[name] = model.fit(train, train_y)
        scores[name] = f1_score(
            val_y, model.predict(val), labels=LABELS, average="macro", zero_division=0
        )
    winner = max(scores, key=scores.get)
    model = models[winner]
    predictions = model.predict(test)
    folder = ROOT / "backend/ml/models"
    joblib.dump(model, folder / "complaint_classifier.joblib", compress=3)
    metadata = {
        "scikit-learn": sklearn.__version__,
        "version": "local-triage-v2",
        "features": winner,
        "dataset_sha256": hashlib.sha256(
            source.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
    }
    (folder / "version.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )
    report = (
        "\n".join(
            [
                "# Complaint routing evaluation",
                "",
                "The corpus contains 108 synthetic English reports in nine classes. Each class has "
                + f"{min(Counter(labels).values())} examples. No real citizen reports or translated examples were evaluated.",
                "",
                f"Stratified split: {len(train)} training, {len(val)} validation, {len(test)} test. The original test split uses seed 42. "
                "Validation uses seed 17 on the remaining rows. Normalized duplicates and unknown labels fail validation. "
                "TF-IDF vocabularies and logistic regressions fit only the training partition. "
                "The word and character candidates were compared on validation macro F1.",
                "",
                "Validation macro F1: "
                + ", ".join(f"{key} {value:.3f}" for key, value in scores.items())
                + ".",
                f"Selected {winner} features. Test accuracy {accuracy_score(test_y, predictions):.3f}.",
                "",
                "\x60\x60\x60text",
                classification_report(
                    test_y, predictions, labels=LABELS, zero_division=0, digits=3
                ).rstrip(),
                "\x60\x60\x60",
                "",
                "Confusion matrix in the class order above. Rows are actual classes and columns are predictions.",
                "",
                "\x60\x60\x60text",
                str(confusion_matrix(test_y, predictions, labels=LABELS)),
                "\x60\x60\x60",
                "",
                "The original published test partition has been inspected before. Three test examples per class give coarse recall estimates. "
                "These results measure the model alone on synthetic data. Production performance, urgency and multilingual routing require independently labelled field data.",
                "",
                "The API preserves citizen selections. An uncalibrated model score below 0.65 falls back to an explicit English, Hindi or Marathi keyword match. "
                "Ties or absent matches enter general review. No probability is assigned to a keyword match. "
                "Suggestions retain their source, version and original-text excerpt. Staff can record a correction.",
                "",
                "Reproduce with \x60python ml/training/train_classifier.py\x60 using the pinned scikit-learn version.",
            ]
        )
        + "\n"
    )
    (ROOT / "docs/ai-pipeline.md").write_bytes(report.encode())
    print(report)


if __name__ == "__main__":
    main()
