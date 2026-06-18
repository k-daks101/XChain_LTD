"""Generate mock crypto transactions for the AML rules engine.

ALL DATA IS FABRICATED — no real wallet addresses, persons, or transactions.

The generator seeds in patterns that should trip each rule, so the engine has
something to find:
  * a few single transactions over $10,000              (rule 1)
  * a structuring cluster: one wallet, several sub-$10k
    transfers summing past $10k within 24h              (rule 2)
  * transactions touching the mock sanctioned list      (rule 3)
  * a high-velocity burst: >5 txns from one wallet
    inside an hour                                       (rule 4)

A fixed random seed makes the output reproducible.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

from rules_engine import SANCTIONED_WALLETS

SEED = 42
OUTPUT = Path(__file__).parent / "transactions.csv"
ASSETS = ["BTC", "ETH", "USDT"]
BASE_TIME = datetime(2026, 6, 1, 9, 0, 0)
FIELDNAMES = ["transaction_id", "timestamp", "from_wallet", "to_wallet", "amount_usd", "asset"]


def _wallet(rng: random.Random) -> str:
    """A fake but realistically-shaped 0x... address."""
    return "0x" + "".join(rng.choice("0123456789abcdef") for _ in range(40))


def generate(path: str | Path = OUTPUT) -> tuple[Path, int]:
    rng = random.Random(SEED)
    wallets = [_wallet(rng) for _ in range(15)]  # ordinary wallet pool
    events: list[tuple] = []  # (timestamp, from, to, amount, asset)

    def ev(ts: datetime, frm: str, to: str, amount: float, asset: str) -> None:
        events.append((ts, frm, to, round(amount, 2), asset))

    # 1) Normal background traffic -------------------------------------------
    t = BASE_TIME
    for _ in range(40):
        t += timedelta(minutes=rng.randint(20, 240))
        frm, to = rng.sample(wallets, 2)
        ev(t, frm, to, rng.uniform(50, 3000), rng.choice(ASSETS))

    # 2) A few single LARGE transactions (> $10k) ----------------------------
    for amt in (12_500.0, 24_000.0, 45_000.0):
        t += timedelta(hours=rng.randint(2, 8))
        frm, to = rng.sample(wallets, 2)
        ev(t, frm, to, amt, rng.choice(ASSETS))

    # 3) STRUCTURING: one wallet, 5 x $2,500 ($12,500) two hours apart -------
    #    Within 24h (trips structuring) but spread out (won't trip velocity).
    structurer = _wallet(rng)
    st = BASE_TIME + timedelta(days=1)
    for _ in range(5):
        st += timedelta(hours=2)
        ev(st, structurer, rng.choice(wallets), 2_500.0, "USDT")

    # 4) HIGH VELOCITY: one wallet, 7 small txns within ~35 min --------------
    #    Sum stays under $10k, so it trips velocity but not structuring.
    bot = _wallet(rng)
    vt = BASE_TIME + timedelta(days=2)
    for _ in range(7):
        vt += timedelta(minutes=5)
        ev(vt, bot, rng.choice(wallets), rng.uniform(200, 600), "ETH")

    # 5) SANCTIONED wallet involvement, both directions ----------------------
    t2 = BASE_TIME + timedelta(days=3)
    ev(t2, rng.choice(wallets), SANCTIONED_WALLETS[0], 3_200.0, "BTC")
    ev(t2 + timedelta(hours=1), SANCTIONED_WALLETS[1], rng.choice(wallets), 7_000.0, "ETH")
    ev(t2 + timedelta(hours=2), rng.choice(wallets), SANCTIONED_WALLETS[2], 850.0, "USDT")

    # Sort chronologically, then assign sequential IDs so the ledger reads
    # naturally top-to-bottom.
    events.sort(key=lambda e: e[0])
    rows = [
        {
            "transaction_id": f"TX{idx:06d}",
            "timestamp": ts.isoformat(),
            "from_wallet": frm,
            "to_wallet": to,
            "amount_usd": f"{amount:.2f}",
            "asset": asset,
        }
        for idx, (ts, frm, to, amount, asset) in enumerate(events, start=1)
    ]

    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return Path(path), len(rows)


if __name__ == "__main__":
    out_path, n = generate()
    print(f"  generated {n} mock transactions -> {out_path}")
