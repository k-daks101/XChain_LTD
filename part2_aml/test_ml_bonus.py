"""Tests for the bonus ML classifier."""
from __future__ import annotations

from rules_engine import load_transactions
from ml_bonus import TRANSACTIONS_CSV, build_rule_label_map, compare_model_to_rules


def test_rule_labels_contain_at_least_fifteen_suspicious_transactions():
    transactions = load_transactions(TRANSACTIONS_CSV)
    labels = build_rule_label_map(transactions)
    assert sum(labels.values()) >= 15


def test_model_comparison_matches_dataset_shape_and_range():
    transactions = load_transactions(TRANSACTIONS_CSV)
    comparison = compare_model_to_rules(transactions)

    assert len(comparison) == len(transactions)
    assert all(item["rule_label"] in {0, 1} for item in comparison)
    assert all(item["ml_prediction"] in {0, 1} for item in comparison)
    assert all(0.0 <= item["ml_probability"] <= 1.0 for item in comparison)
