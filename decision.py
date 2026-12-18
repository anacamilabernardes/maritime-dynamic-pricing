"""D-20 booking limits. A TEU is a single 20-foot dry container here."""

import numpy as np
import pandas as pd
from scipy.stats import poisson
import pyomo.environ as pm
from pathlib import Path

DATA = Path(__file__).parent / "data"
# Row per leg. Remaining TEU, tonnes and contractual m3 headroom.
CAP = np.array([[95, 1450, 2700], [105, 1480, 2820], [100, 1500, 2700]])
OD = [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)]
OFFER = np.tile([1, 14, 26], (3, 1))


def optimize(size, factor, cost_factor):
    frame = pd.read_csv(DATA / "plan.csv")
    residual = CAP - size * OFFER
    if (residual < 0).any():
        raise ValueError("Block exceeds available capacity")
    m = pm.ConcreteModel()
    parts = []
    weights = []
    values = []
    for row in frame.itertuples():
        a, b = OD[row.od]
        use = np.zeros_like(CAP)
        use[a:b] = [
            1,
            [18, 12, 15, 17, 13, 16][row.od],
            [23, 28, 27, 21, 29, 26][row.od],
        ]
        cost = (460 + 180 * (b - a)) * cost_factor
        mu = row.forecast * factor
        # k-th authorized booking earns value only if at least k requests arrive.
        for k in range(1, int(residual[a:b, 0].min()) + 1):
            tail = poisson.sf(k - 1, mu)
            if tail < 1e-8:
                break
            parts.append((row.Index, tail, row.price, row.risk, use))
            weights.append(use)
            values.append(float(tail * (1 - row.risk) * (row.price - cost)))
    m.x = pm.Var(range(len(parts)), domain=pm.Binary)
    m.limit = pm.ConstraintList()
    for leg in range(3):
        for resource in range(3):
            terms = [
                int(u[leg, resource]) * m.x[i]
                for i, u in enumerate(weights)
                if u[leg, resource]
            ]
            if terms:
                m.limit.add(sum(terms) <= int(residual[leg, resource]))
    m.obj = pm.Objective(
        expr=sum(v * m.x[i] for i, v in enumerate(values)), sense=pm.maximize
    )
    if parts:
        solver = pm.SolverFactory("appsi_highs")
        solver.options["mip_rel_gap"] = 1e-7
        result = solver.solve(m)
        pm.assert_optimal_termination(result)
    # Equal usage and decreasing marginal values permit canonical prefix ordering.
    quota = np.zeros(len(frame), int)
    for i, (j, *_) in enumerate(parts):
        quota[j] += round(pm.value(m.x[i]))
    sales = rev = cm = 0.0
    loaded = np.zeros_like(CAP, dtype=float)
    reserved = np.zeros_like(CAP)
    for j, tail, price, risk, use in parts:
        if quota[j] <= 0:
            continue
        quota[j] -= 1
        sales += tail
        rev += tail * (1 - risk) * price
        loaded += tail * (1 - risk) * use
        reserved += use
        cm += (
            tail
            * (1 - risk)
            * (
                price
                - (460 + 180 * (OD[frame.od[j]][1] - OD[frame.od[j]][0])) * cost_factor
            )
        )
    assert np.all(reserved <= residual)
    return cm, rev, loaded, frame.forecast.sum() * factor - sales


def decide(price=2650, size=50, demand=1.0, cost=1.0, cancel=0.08):
    reject = optimize(0, demand, cost)
    accept = optimize(size, demand, cost)
    lost = reject[0] - accept[0]
    incremental = (price - 1000 * cost) * size * (1 - cancel)
    floor = 1000 * cost + lost / (size * (1 - cancel))
    yes = incremental >= lost
    choice = accept if yes else reject
    revenue = choice[1] + (price * size * (1 - cancel) if yes else 0)
    load = choice[2] + (size * (1 - cancel) * OFFER if yes else 0)
    return dict(
        demand_factor=demand,
        cost_factor=cost,
        price=price,
        teu=size,
        block_cancel=cancel,
        action="ACCEPT" if yes else "DECLINE",
        opportunity_cost=round(lost, 2),
        floor_per_teu=round(floor, 2),
        accept_margin=round(accept[0] + incremental, 2),
        decline_margin=round(reject[0], 2),
        gain_vs_decline=round(incremental - lost, 2),
        revenue_per_available_teu_leg=round(revenue / CAP[:, 0].sum(), 2),
        occupancy_pct=round(100 * load[:, 0].sum() / CAP[:, 0].sum(), 2),
        rejected_teu=round(choice[3] + (0 if yes else size), 2),
    )


if __name__ == "__main__":
    rows = [
        decide(demand=d, cost=c) for d, c in [(0.75, 1), (1, 1), (1.25, 1), (1, 1.2)]
    ]
    pd.DataFrame(rows).to_csv(DATA / "scenarios.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))
