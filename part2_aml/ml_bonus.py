"""Bonus ML classifier for the AML transaction dataset.

This script trains a lightweight logistic regression model on the mock
transactions and compares its predictions against the existing rules engine.

The intent is not to replace the deterministic rules. It is a proof of concept
showing how a supervised model behaves on the same ledger, using the rule-based
alerts as labels.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict, deque
from datetime import timedelta
from pathlib import Path

from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.pipeline import Pipeline

from rules_engine import Transaction, load_transactions, run_all_rules

HERE = Path(__file__).resolve().parent
TRANSACTIONS_CSV = HERE / "transactions.csv"
OUTPUT_PATH = HERE / "ml_comparison.json"


def build_rule_label_map(transactions: list[Transaction]) -> dict[str, int]:
    """Derive binary suspicious labels from the existing rules engine output."""
    alerts = run_all_rules(transactions)
    suspicious_ids = {alert.transaction_id for alert in alerts}
    return {txn.transaction_id: int(txn.transaction_id in suspicious_ids) for txn in transactions}


def _wallet_activity_features(transactions: list[Transaction]) -> dict[str, dict[str, float]]:
    """Build rolling sender features for each transaction.

    These are intentionally simple and explainable: counts and totals over the
    past hour and past 24 hours for the sending wallet.
    """
    ordered = sorted(transactions, key=lambda txn: txn.timestamp)
    per_txn: dict[str, dict[str, float]] = {}
    one_hour = timedelta(hours=1)
    one_day = timedelta(hours=24)
    hour_windows: dict[str, deque[tuple]] = defaultdict(deque)
    day_windows: dict[str, deque[tuple]] = defaultdict(deque)

    for txn in ordered:
        hour_window = hour_windows[txn.from_wallet]
        day_window = day_windows[txn.from_wallet]

        while hour_window and txn.timestamp - hour_window[0][0] > one_hour:
            hour_window.popleft()
        while day_window and txn.timestamp - day_window[0][0] > one_day:
            day_window.popleft()

        hour_count = len(hour_window) + 1
        day_count = len(day_window) + 1
        day_total = sum(amount for _, amount in day_window) + txn.amount_usd
        hour_total = sum(amount for _, amount in hour_window) + txn.amount_usd

        per_txn[txn.transaction_id] = {
            "sender_count_1h": float(hour_count),
            "sender_total_1h": float(hour_total),
            "sender_count_24h": float(day_count),
            "sender_total_24h": float(day_total),
        }

        hour_window.append((txn.timestamp, txn.amount_usd))
        day_window.append((txn.timestamp, txn.amount_usd))

    return per_txn


def build_feature_rows(transactions: list[Transaction]) -> list[dict[str, float | int | str]]:
    """Convert transactions into a feature table for scikit-learn."""
    rolling = _wallet_activity_features(transactions)
    rows: list[dict[str, float | int | str]] = []
    for txn in transactions:
        rows.append({
            "amount_usd": txn.amount_usd,
            "log_amount_usd": math.log1p(txn.amount_usd),
            "hour_of_day": txn.timestamp.hour,
            "day_of_week": txn.timestamp.weekday(),
            "asset": txn.asset,
            "from_wallet_prefix": txn.from_wallet[:6],
            "to_wallet_prefix": txn.to_wallet[:6],
            "sender_count_1h": rolling[txn.transaction_id]["sender_count_1h"],
            "sender_total_1h": rolling[txn.transaction_id]["sender_total_1h"],
            "sender_count_24h": rolling[txn.transaction_id]["sender_count_24h"],
            "sender_total_24h": rolling[txn.transaction_id]["sender_total_24h"],
        })
    return rows


def train_classifier(transactions: list[Transaction]):
    """Fit a logistic regression model on the mock transactions."""
    labels = build_rule_label_map(transactions)
    feature_rows = build_feature_rows(transactions)
    y = [labels[txn.transaction_id] for txn in transactions]

    model = Pipeline([
        ("vectorizer", DictVectorizer(sparse=True)),
        ("classifier", LogisticRegression(max_iter=1000, class_weight="balanced", solver="liblinear", random_state=42)),
    ])
    model.fit(feature_rows, y)
    return model, feature_rows, y, labels


def compare_model_to_rules(transactions: list[Transaction]) -> list[dict[str, object]]:
    """Run the classifier and compare its outputs to the rule engine labels."""
    model, feature_rows, y_true, labels = train_classifier(transactions)
    probabilities = model.predict_proba(feature_rows)[:, 1]
    y_pred = model.predict(feature_rows)

    comparison: list[dict[str, object]] = []
    for txn, actual, predicted, probability in zip(transactions, y_true, y_pred, probabilities):
        comparison.append({
            "transaction_id": txn.transaction_id,
            "timestamp": txn.timestamp.isoformat(),
            "rule_label": int(actual),
            "ml_prediction": int(predicted),
            "ml_probability": round(float(probability), 4),
            "agreement": bool(int(actual) == int(predicted)),
        })

    suspicious_count = sum(y_true)
    agreement_rate = sum(item["agreement"] for item in comparison) / len(comparison)
    f1 = f1_score(y_true, y_pred)

    print("\nBonus ML comparison report")
    print("=" * 60)
    print(f"Transactions evaluated : {len(transactions)}")
    print(f"Rule-labeled suspicious: {suspicious_count}")
    print(f"Model agreement rate    : {agreement_rate:.2%}")
    print(f"Model F1 score          : {f1:.3f}")
    print("\nClassification report vs. rule labels:")
    print(classification_report(y_true, y_pred, target_names=["clean", "suspicious"], digits=3))
    print("Confusion matrix [clean, suspicious]:")
    print(confusion_matrix(y_true, y_pred).tolist())

    disagreements = [item for item in comparison if not item["agreement"]]
    if disagreements:
        print("\nSample disagreements:")
        for item in disagreements[:5]:
            print(
                f"  {item['transaction_id']} at {item['timestamp']}: "
                f"rule={item['rule_label']} model={item['ml_prediction']} "
                f"p(suspicious)={item['ml_probability']:.3f}"
            )
    else:
        print("\nNo disagreements between the model and the rule labels on this dataset.")

    output = {
        "suspicious_labeled_transactions": suspicious_count,
        "agreement_rate": round(agreement_rate, 4),
        "f1_score": round(float(f1), 4),
        "rows": comparison,
    }
    OUTPUT_PATH.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"\nComparison JSON written to {OUTPUT_PATH}")
    return comparison


def main() -> int:
    if not TRANSACTIONS_CSV.exists():
        print("transactions.csv not found — run python generate_transactions.py first.")
        return 1

    transactions = load_transactions(TRANSACTIONS_CSV)
    compare_model_to_rules(transactions)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())