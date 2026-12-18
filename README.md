# Dispatch • where did trips run long?

A dispatcher needs a short list of journeys to investigate before changing buffers. The model uses pickup hour, weekday, taxi colour and recorded miles. It reduces overall absolute error by 13.1% in a retrospective comparison.

The JFK to Central Park trip took 72.13 minutes versus 44.10 estimated. Check the route log and waiting time before adding a buffer. A single delay cannot establish congestion. Repeated delays on comparable journeys would justify testing a route-specific buffer.

Review the [largest overruns](dispatch/review.csv) and [shift performance](dispatch/audit.csv). For live dispatch replace measured miles with planned route miles, retrain and validate on future pickups. Monitor missed pickups alongside added idle minutes.

Use Python 3.12 in a fresh virtual environment. Run from the repository root. Network access is needed on first run. Rebuilding overwrites generated reports. Save edited reviews separately.

```bash
python -m pip install -r requirements.txt
python run.py
python checks.py
python render.py
```

[Taxi source](https://github.com/mwaskom/seaborn-data/blob/master/taxis.csv)

The taxi sample has 6,433 rows. Keep positive fares and distances with durations above zero and at most three hours. Train on 5,013 trips completed before 25 March 2019 and evaluate on 1,369 later pickups. Distance is recorded after the trip, so these are retrospective audits. Compare with median fare or time by taxi colour and rounded mileage, capped at 20 miles for grouping.

A seeded 80-tree random forest uses a minimum of six observations per leaf. SQL reconciles predictions by six-hour shift. Positive gaps mean actual exceeded estimate. These single temporal splits need rolling validation before rollout. Review decisions are human annotations, never automatic overrides.

Open dashboard.html locally. Export decisions before closing the tab. Historical public data only. See scores.csv for mean absolute errors in minutes.
