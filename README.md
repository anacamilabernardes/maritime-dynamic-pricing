# Maritime Dynamic Pricing & Cargo Capacity Optimization

**Should a carrier accept a 50-TEU booking at BRL 2,650 per TEU, or reserve space for later requests?** A higher demand forecast can make the same offer unattractive. This prototype forecasts bookings and computes the minimum rate that covers the expected margin lost on displaced cargo.

| Future demand | Break-even rate (BRL/TEU) | Expected margin change if accepted (BRL) | Decision |
|---|---:|---:|---|
| −25% | 2,094.33 | +25,560.77 | Accept |
| Base | 2,593.24 | +2,611.15 | Accept |
| +25% | 2,870.77 | −10,155.41 | Decline |

**Forecast evaluation.** Across 2,208 held-out observations from July to December 2025, LightGBM achieved 18.39% weighted absolute percentage error versus 26.31% for historical group means. The simulated network covers 15 ships and 10 ports. The booking optimizer evaluates one three-leg service at a time.

**Try it locally.** Download or clone this repository and open [index.html](index.html) in a browser. Compare the base case with 25% higher demand, then raise the offer to BRL 2,900. The page uses [precomputed scenarios](data/scenarios.csv) for 50 TEU. Run the API below to change the booking size or cancellation probability.

All data and financial outcomes are simulated. No customer records or observed freight rates are included.

## Reproduce the core experiment

Use Python 3.12 in a fresh environment with OpenMP available for LightGBM. Commands below assume a Unix shell and the extracted project folder.

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python model.py
    python decision.py
    python demo.py
    python -m unittest -v test_case
    python -m uvicorn api:app --port 8000

Open http://localhost:8000/docs to try GET /decision?price=2650&size=50&demand=1.25&cost=1&cancel=0.08 . Size is a whole number from 1 to 95. Demand and cost are multipliers. Cancel is the all-or-nothing contract cancellation probability. The root URL serves the offline page. The API recomputes both optimizations for every request, serialized for solver safety. No production latency or authentication guarantees.

Optional Docker build for the inference API only (untested here).

    docker build -t cabotage-demo .
    docker run --rm -p 127.0.0.1:8000:8000 cabotage-demo

## Optional experiments and storage

    python -m pip install -r extras.txt
    python research.py
    python track.py
    python spark_check.py
    python db.py

Spark needs Java and writes lane_summary.csv after checking keys and counts. MLflow writes a local mlruns directory. The PostgreSQL script requires DATABASE_URL for a disposable database you own. It creates maritime_demo_history and inserts missing rows without replacing existing keys. Use an empty database for each changed simulation. PostgreSQL and the container were not integration-tested. Spark and PostgreSQL are optional, independent of the pandas training path.

## Data and timing

history.csv has 731 departure dates × 6 origin-destination products × 2 booking windows. Each ship recurs every 15 days on a fixed service. This schedule abstracts away repositioning and sailing time. The five corridors and ten port labels are illustrative. There is no fleet routing or stowage certification.

- departure, ship, route, od, origin, destination identify a sailing and an interval on it. Route and od are zero-based. OD order is (0,1), (0,2), (0,3), (1,2), (1,3), (2,3) for four consecutive calls.
- lead 15 and 5 represent disjoint future sales windows. Each request is one 20-foot box. month and weekday refer to departure, Monday = 0. index_level is a simulated market signal assumed observable when quoting. log_rate is the natural log of a randomly assigned multiplier on the tariff. price is BRL per TEU.
- requests is unconstrained gross demand, including potential customers who could be displaced. cancelled counts potential cancellations for these units. These are simulator labels. Real bookings alone would censor demand and rejected customers would have unobserved cancellation outcomes.
- holdout.csv contains predictions at posted prices and known synthetic index values. Training uses departures before June 11, 2025. June 11–30 is excluded. Evaluation covers July–December 2025. The baseline is the training mean by service, OD and lead. WAPE = total absolute error / total requests. Cancellation Brier is unit-weighted squared probability error.
- plan.csv represents a hypothetical July 4, 2025 departure at D-20 with reference tariffs and a neutral index. It is a planning scenario, not a replay of its observed prices. Forecast and risk are per OD and window. The block has a separate assumed cancellation probability.
- metrics.json and research.json record held-out and simulated metrics. scenarios.csv summarizes four D-20 scenarios. Demand shocks multiply Poisson means. Cost shocks affect variable costs only.

## Decision model

The key question is whether accepting a firm offered price protects enough margin to offset displaced demand. Current cargo uses 14 t and 26 m³ per TEU on all three legs. Contractual residual limits by leg are (95,1450,2700), (105,1480,2820), (100,1500,2700) in TEU, tonnes and m³. These are remaining commercial limits. Physical compatibility, reefer plugs, hazardous cargo and vessel stability are outside scope. Each future OD has a fixed cargo mix defined in decision.py. Future unit cost is 460 + 180 × legs. Contract cost is 1000 per TEU.

For each class j, future requests follow Poisson with predicted mean. The k-th quota unit earns P(requests >= k) × (1 − cancellation probability) × unit contribution. Pyomo/HiGHS maximizes the sum over binary quota units under all nine leg-resource limits. Within a class the weights are identical and values decrease, so selected units can be assigned in prefix order. Tiny tails below 1e-8 are truncated. Booking limits are chosen before demand realizes. Unused reservations cannot be dynamically reassigned in this version. No overbooking or resale after cancellation. Cost applies only to cargo shipped.

Solve once with all remaining capacity and once with the block reserved. The difference in future contribution is opportunity cost. Break-even = block unit cost + opportunity cost / (size × probability of fulfillment). Compare against the unrounded threshold. Infeasible blocks are rejected by input bounds. A lower quote can be countered at or above the floor, but the probability of a client accepting a counteroffer is not modeled.

KPI definitions for the selected policy: accept_margin and decline_margin are expected voyage contribution on remaining business before fixed costs. rejected_teu includes expected unserved requests plus the block if declined. Occupancy is expected loaded TEU-legs divided by 300 residual TEU-legs. Revenue uses the same denominator. A through container consumes three leg slots and earns its freight once. Totals are not vessel-wide accounting profit.

## Research and next validation

Synthetic demand has price exponent −1.6. Compare the log ratio of mean quantities across the high and low randomized tariffs with the EconML partially linear slope for demand versus log multiplier, divided by mean quantity. The latter is a local approximation. Neither is a market elasticity estimate. The bidding policy does not ingest the DML coefficient.

research.py also runs a separate tabular epsilon-greedy contextual bandit. Each quote has a low or high demand regime. Three price arms have explicit simulated conversion probabilities. Reward is booked margin, zero otherwise. There are 20 paired seeds × 10,000 interactions and a fixed-price comparator. Simulated rewards use common random draws. No live testing or inventory feedback. Do not claim a joint end-to-end bandit deployment.

Next steps: log quote propensities and rejections, validate with rolling forecast origins, calibrate demand tails and cancellations, compare against first-come-first-served under identical demand paths, then reoptimize after each arrival. Require safe price bounds, inventory checks and human review before any policy trial.
