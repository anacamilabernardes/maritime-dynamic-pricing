"""Separate offline experiments. Neither policy sets the D-20 contract price."""

import json
import numpy as np
import pandas as pd
from econml.dml import LinearDML
from sklearn.ensemble import RandomForestRegressor
from sklearn.dummy import DummyRegressor
from model import DATA, X


def estimate():
    df = pd.read_csv(DATA / "history.csv")
    tr = df[df.departure < "2025-06-11"]
    controls = tr[[c for c in X if c != "log_rate"]]
    # Randomized log prices. Estimate dE[Q]/dlog(P) and scale by mean demand.
    est = LinearDML(
        model_y=RandomForestRegressor(
            n_estimators=60, min_samples_leaf=12, random_state=1
        ),
        model_t=DummyRegressor(),
        cv=3,
        random_state=1,
    )
    est.fit(
        tr.requests.to_numpy(),
        tr.log_rate.to_numpy(),
        W=controls.to_numpy(),
        inference=None,
    )
    return float(est.intercept_ / tr.requests.mean())


def bandit(seed):
    # Two observable regimes, three fixed arms. One independent quote per step.
    rng = np.random.default_rng(seed)
    prices = np.array([2200, 2650, 3100])
    conversion = np.array([[0.82, 0.54, 0.25], [0.95, 0.89, 0.79]])
    counts = np.zeros((2, 3))
    means = np.zeros((2, 3))
    total = base = 0
    for t in range(10000):
        ctx = rng.integers(2)
        arm = rng.integers(3) if rng.random() < 0.1 else means[ctx].argmax()
        u = rng.random()
        reward = (prices[arm] - 1000) * int(u < conversion[ctx, arm])
        counts[ctx, arm] += 1
        means[ctx, arm] += (reward - means[ctx, arm]) / counts[ctx, arm]
        total += reward
        base += (prices[1] - 1000) * int(u < conversion[ctx, 1])
    return total / 10000, base / 10000


if __name__ == "__main__":
    scores = np.array([bandit(i) for i in range(20)])
    results = dict(
        dml_local_elasticity=estimate(),
        bandit_cm=float(scores[:, 0].mean()),
        fixed_cm=float(scores[:, 1].mean()),
        paired_delta_sd=float(np.std(scores[:, 0] - scores[:, 1], ddof=1)),
    )
    (DATA / "research.json").write_text(json.dumps(results, indent=2))
    print(results)
