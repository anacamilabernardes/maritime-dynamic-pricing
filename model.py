"""Synthetic cabotage experiment. All currency amounts are BRL."""

from pathlib import Path
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor, LGBMClassifier

ROOT = Path(__file__).parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
ROUTES = [
    ["Santos", "Rio de Janeiro", "Salvador", "Suape"],
    ["Rio Grande", "Itapoa", "Santos", "Salvador"],
    ["Paranagua", "Santos", "Suape", "Pecem"],
    ["Manaus", "Pecem", "Suape", "Salvador"],
    ["Suape", "Salvador", "Santos", "Rio Grande"],
]
# Include a separate port of call on the fourth corridor.
ROUTES[3][1] = "Vila do Conde"
OD = [(a, b) for a in range(3) for b in range(a + 1, 4)]
X = ["route", "od", "month", "weekday", "lead", "log_rate", "index_level"]


def simulate():
    rng = np.random.default_rng(42)
    rows = []
    for day, date in enumerate(pd.date_range("2024-01-01", "2025-12-31")):
        ship = day % 15
        route = ship % 5
        index = 1 + 0.09 * np.sin(day / 50) + rng.normal(0, 0.04)
        for k, (a, b) in enumerate(OD):
            for lead in [15, 5]:
                # Randomized posted rate before demand, including zero responses.
                multiplier = rng.choice([0.9, 1.0, 1.1])
                rate = 1000 + 650 * (b - a) + 100 * route + 200 * (lead == 5)
                base = (10 + 2 * k + route) * (1 + 0.2 * np.cos(date.month * np.pi / 6))
                demand = rng.poisson(
                    base * index * multiplier ** (-1.6) * (1 + 0.2 * (lead == 5))
                )
                prob = 0.03 + 0.005 * lead + 0.012 * route + 0.03 * (b - a == 3)
                cancel = rng.binomial(demand, prob)
                rows.append(
                    [
                        date,
                        ship + 1,
                        route,
                        k,
                        *[ROUTES[route][j] for j in (a, b)],
                        date.month,
                        date.weekday(),
                        lead,
                        np.log(multiplier),
                        index,
                        round(rate * multiplier, 2),
                        demand,
                        cancel,
                    ]
                )
    df = pd.DataFrame(
        rows,
        columns=[
            "departure",
            "ship",
            "route",
            "od",
            "origin",
            "destination",
            "month",
            "weekday",
            "lead",
            "log_rate",
            "index_level",
            "price",
            "requests",
            "cancelled",
        ],
    )
    df.to_csv(DATA / "history.csv", index=False)
    return df


def fit(df):
    # July 1 forecast origin minus 20 days. Only fully settled voyages are used.
    tr = df[df.departure < "2025-06-11"].copy()
    te = df[df.departure >= "2025-07-01"].copy()
    opts = dict(
        n_estimators=95,
        num_leaves=15,
        learning_rate=0.07,
        n_jobs=1,
        verbosity=-1,
        random_state=7,
    )
    demand = LGBMRegressor(objective="poisson", **opts).fit(tr[X], tr.requests)
    # Weighted binary rows reproduce the per-unit binomial loss.
    x = pd.concat([tr[X], tr[X]], ignore_index=True)
    y = np.repeat([1, 0], len(tr))
    w = np.r_[tr.cancelled, tr.requests - tr.cancelled]
    cancel = LGBMClassifier(**opts).fit(x, y, sample_weight=w)
    pred = demand.predict(te[X])
    baseline = te.join(
        tr.groupby(["route", "od", "lead"]).requests.mean().rename("avg"),
        on=["route", "od", "lead"],
    ).avg
    p = cancel.predict_proba(te[X])[:, 1]
    te["predicted"] = pred
    te["cancel_prob"] = p
    te.to_csv(DATA / "holdout.csv", index=False)

    def brier(q):
        return (
            te.cancelled * (1 - q) ** 2 + (te.requests - te.cancelled) * q**2
        ).sum() / te.requests.sum()

    metrics = dict(
        train_rows=len(tr),
        test_rows=len(te),
        wape=float(abs(te.requests - pred).sum() / te.requests.sum()),
        baseline_wape=float(abs(te.requests - baseline).sum() / te.requests.sum()),
        cancel_brier=float(brier(p)),
        constant_brier=float(brier(tr.cancelled.sum() / tr.requests.sum())),
    )
    # Random assignment allows comparison of mean quantities at the two prices.
    means = tr.groupby("log_rate").requests.mean()
    metrics["elasticity"] = float(
        np.log(means.iloc[-1] / means.iloc[0]) / np.log(1.1 / 0.9)
    )
    # D-20 planning inputs. No future demand, outcomes or realized market index.
    case = te[(te.departure == "2025-07-04")].copy()
    case["log_rate"] = 0.0
    case["index_level"] = 1.0
    case["route"] = 0
    case["price"] = [
        1000 + 650 * (OD[k][1] - OD[k][0]) + 200 * (lead == 5)
        for k, lead in zip(case.od, case.lead)
    ]
    case["forecast"] = demand.predict(case[X])
    case["risk"] = cancel.predict_proba(case[X])[:, 1]
    case[["od", "lead", "price", "forecast", "risk"]].to_csv(
        DATA / "plan.csv", index=False
    )
    return metrics


if __name__ == "__main__":
    import json

    results = fit(simulate())
    (DATA / "metrics.json").write_text(json.dumps(results, indent=2))
    print(results)
