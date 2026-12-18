from __future__ import annotations

from typing import Iterable
from sklearn.metrics import classification_report, confusion_matrix, f1_score, precision_score, recall_score

CLASSES = ["fluent_covered", "fluent_skip", "acoustic_stumble"]


def keyword_only_baseline_predict(node_status_with_dsp: str, is_covered: bool) -> str:
    """Transcript-only keyword checklist baseline: sees only covered vs missing, blind to hesitation."""
    if is_covered:
        return "fluent_covered"
    return "fluent_skip"


def evaluate_predictions(y_true: list[str], y_pred: list[str], labels: list[str] | None = None) -> dict:
    lbls = labels or CLASSES
    macro_f1 = float(f1_score(y_true, y_pred, labels=lbls, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_true, y_pred, labels=lbls, average="weighted", zero_division=0))
    precision = float(precision_score(y_true, y_pred, labels=lbls, average="macro", zero_division=0))
    recall = float(recall_score(y_true, y_pred, labels=lbls, average="macro", zero_division=0))
    acc = sum(1 for a, b in zip(y_true, y_pred) if a == b) / max(1, len(y_true))
    cm = confusion_matrix(y_true, y_pred, labels=lbls).tolist()
    report = classification_report(y_true, y_pred, labels=lbls, output_dict=True, zero_division=0)
    return {
        "labels": lbls,
        "count": len(y_true),
        "accuracy": round(acc, 4),
        "macro_precision": round(precision, 4),
        "macro_recall": round(recall, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "confusion_matrix": cm,
        "per_class": {
            c: {
                "precision": round(float(report[c]["precision"]), 4),
                "recall": round(float(report[c]["recall"]), 4),
                "f1": round(float(report[c]["f1-score"]), 4),
                "support": int(report[c]["support"]),
            }
            for c in lbls
        },
    }


def summarize_crossover(runs: Iterable[dict]) -> dict:
    items = list(runs)
    if not items:
        return {
            "count": 0,
            "mean_quiz_before": 0.0,
            "mean_quiz_after": 0.0,
            "mean_quiz_lift_pp": 0.0,
            "mean_gaps_caught": 0.0,
            "mean_readiness_before": 0.0,
            "mean_readiness_after": 0.0,
            "synthetic_count": 0,
            "live_count": 0,
        }
    n = len(items)
    mb = sum(r["quiz_before_score"] for r in items) / n
    ma = sum(r["quiz_after_score"] for r in items) / n
    mg = sum(r["gaps_caught_after"] for r in items) / n
    rb = sum(r["attempt1_readiness"] for r in items) / n
    ra = sum(r["attempt2_readiness"] for r in items) / n
    syn = sum(1 for r in items if r.get("is_synthetic"))
    return {
        "count": n,
        "mean_quiz_before": round(mb, 1),
        "mean_quiz_after": round(ma, 1),
        "mean_quiz_lift_pp": round(ma - mb, 1),
        "mean_gaps_caught": round(mg, 2),
        "mean_readiness_before": round(rb, 1),
        "mean_readiness_after": round(ra, 1),
        "synthetic_count": syn,
        "live_count": n - syn,
    }
