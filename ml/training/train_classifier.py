"""Train and evaluate the synthetic English complaint-routing baseline."""

from pathlib import Path
import csv
import json
import joblib
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    with (ROOT / "ml/datasets/complaints.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    texts = [r["text"] for r in rows]
    targets = [r["category"] for r in rows]
    assert len({t.casefold().strip() for t in texts}) == len(texts), "Duplicate texts"
    train, test, y_train, y_test = train_test_split(
        texts, targets, stratify=targets, test_size=0.25, random_state=42
    )
    model = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), strip_accents="unicode"),
        LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42),
    )
    model.fit(train, y_train)
    pred = model.predict(test)
    folder = ROOT / "backend/ml/models"
    folder.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, folder / "complaint_classifier.joblib", compress=3)
    (folder / "version.json").write_text(
        json.dumps({"scikit-learn": sklearn.__version__}) + "\n"
    )
    lines = [
        "# Complaint classification baseline",
        "",
        "All examples are synthetic English-language reports. Accuracy on this small corpus does not measure performance on real complaints or other languages.",
        "",
        f"scikit-learn {sklearn.__version__}. Stratified holdout with seed 42. Training rows {len(train)}, test rows {len(test)}. The bundled model was fit only on the training rows.",
        "",
        f"Holdout accuracy {accuracy_score(y_test, pred):.3f}",
        "",
        "```text",
        classification_report(y_test, pred, digits=3, zero_division=0).rstrip(),
        "```",
        "",
        "Confusion matrix in the class order above. Rows are actual classes and columns are predictions.",
        "",
        "```text",
        str(confusion_matrix(y_test, pred, labels=model.classes_)),
        "```",
        "",
        "Reproduce with `python ml/training/train_classifier.py` from the repository root.",
    ]
    report = "\n".join(lines) + "\n"
    (ROOT / "docs/ai-pipeline.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
