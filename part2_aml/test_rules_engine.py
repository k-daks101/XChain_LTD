"""Unit tests for the AML rules engine.

Run with:  pytest -v

Each test builds a tiny in-memory list of transactions so the rule under test
has an unambiguous, hand-checkable input. No CSV or external data needed.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from rules_engine import (
    SANCTIONED_WALLETS,
    Transaction,
    rule_high_velocity,
    rule_large_transaction,
    rule_sanctioned_address,
    rule_structuring,
    run_all_rules,
)

T0 = datetime(2026, 1, 1, 12, 0, 0)
W1 = "0x" + "a" * 40
W2 = "0x" + "b" * 40


def tx(tid, minutes=0, frm=W1, to=W2, amount=1000.0, asset="ETH") -> Transaction:
    return Transaction(tid, T0 + timedelta(minutes=minutes), frm, to, amount, asset)


def test_large_transaction_flags_strictly_above_threshold():
    txns = [tx("T1", amount=10_001), tx("T2", amount=10_000), tx("T3", amount=500)]
    flagged = {a.transaction_id for a in rule_large_transaction(txns)}
    assert flagged == {"T1"}  # exactly 10k and below are not "above" the threshold


def test_structuring_detects_split_within_24h():
    # Three transfers from one wallet, 8h apart, summing $12k.
    txns = [tx("S1", 0, amount=4000), tx("S2", 8 * 60, amount=4000), tx("S3", 16 * 60, amount=4000)]
    flagged = {a.transaction_id for a in rule_structuring(txns)}
    assert flagged == {"S1", "S2", "S3"}
    assert all(a.recommended_action == "escalate" for a in rule_structuring(txns))


def test_structuring_ignores_small_sums_and_spread_out_txns():
    under_threshold = [tx("A1", 0, amount=3000), tx("A2", 60, amount=3000)]
    assert rule_structuring(under_threshold) == []
    # Same wallet but more than 24h apart -> the two never share a window.
    spread = [tx("B1", 0, amount=8000), tx("B2", 25 * 60, amount=8000)]
    assert rule_structuring(spread) == []


def test_sanctioned_flagged_in_both_directions_and_blocked():
    sent_to = tx("X1", 0, to=SANCTIONED_WALLETS[0])
    received_from = tx("X2", 1, frm=SANCTIONED_WALLETS[1])
    clean = tx("X3", 2)
    alerts = rule_sanctioned_address([sent_to, received_from, clean])
    assert {a.transaction_id for a in alerts} == {"X1", "X2"}
    assert all(a.recommended_action == "block" for a in alerts)


def test_high_velocity_needs_more_than_five_in_an_hour():
    burst = [tx(f"V{i}", minutes=i * 5) for i in range(6)]  # 6 within 25 min
    flagged = {a.transaction_id for a in rule_high_velocity(burst)}
    assert flagged == {f"V{i}" for i in range(6)}
    # Exactly five in the window is not "more than five".
    five = [tx(f"F{i}", minutes=i * 5) for i in range(5)]
    assert rule_high_velocity(five) == []


def test_every_alert_carries_the_required_fields():
    txns = [tx("T1", amount=50_000), tx("T2", 1, to=SANCTIONED_WALLETS[0])]
    alerts = run_all_rules(txns)
    assert alerts, "expected at least one alert"
    for a in alerts:
        assert a.transaction_id and a.wallet_address and a.rule_triggered
        assert a.timestamp and a.detail
        assert a.recommended_action in {"review", "escalate", "block"}
