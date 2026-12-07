# Predicting a new customer's wait

The supervised target is seconds from token creation to first valid call. The model advises the prospective wait and the same estimate is recorded at join. Remaining wait, FIFO, counter eligibility, dispatch and all lifecycle rules still use the existing queue engine. An estimate is approximate and a near-zero predicted wait does not reserve a counter.

Feature schema 1 contains waiting customers ahead **before insertion**, operating eligible counters, available eligible counters, configured minutes, typical service minutes and the operational baseline in seconds. Typical duration comes from the existing recent completed-session mean when at least three durations are available, otherwise configured duration applies. Live capture and synthetic generation share that implementation. Scope IDs and personal identifiers are excluded from the feature vector. Call time is the training label source and never a feature.

Migration 0004 adds one observation per successfully issued private token. It records the snapshot, baseline, optional model result and model version in the issuing transaction. Token creation is the observation timestamp and the token's first call supplies the label. Earlier tokens remain available for operational reports. They have no reconstructed prediction rows.

## Model approval and runtime

Candidate fitting and runtime use Python’s standard library. The fitted Ridge model is a small JSON coefficient vector in the fixed backend model directory, with an intercept, feature ranges and metadata. The runtime reads it once per app startup. It accepts only a current, schema-compatible, synthetic artifact that passes the gates and an explicit fictional organization scope. The database must be on loopback and the app must be in development or test mode. There is no HTTP upload or model path parameter. Keep the JSON and dataset under project-owner control. No pickle or executable artifact is used.

The admission policy requires at least 300 training and 100 evaluation examples, at least 75% prediction coverage, 5% lower test MAE, no increase in RMSE, absolute bias at most 2 minutes, and acceptable performance for slices with at least 100 examples. The slice ceiling is the larger of a 25% relative or 0.5 minute absolute increase in MAE. Artifacts are limited to 180 days. Inputs outside training ranges, unavailable baselines, absent or incompatible artifacts and invalid predictions fall back. A synthetic model never runs in hosted mode. An operational promotion policy for authorized observed data remains future work.

## Reproduce on Windows ARM64

Run these commands from `backend` in the existing PowerShell session. No execution-policy changes or ML packages are required. The normal backend prerequisites still apply.

~~~powershell
.\.venv\Scripts\python.exe -m app.prediction.training generate model-artifacts/mixed.json --seed 2026
.\.venv\Scripts\python.exe -m app.prediction.training train model-artifacts/mixed.json --output model-artifacts/mixed-model.json
.\.venv\Scripts\python.exe -m app.prediction.training generate model-artifacts/quiet.json --profile quiet --seed 3018
.\.venv\Scripts\python.exe -m app.prediction.training train model-artifacts/quiet.json
~~~

The CLI validates features, unique token keys and chronological labels before training. The two JSON datasets and model artifacts are Git-ignored. To export explicitly authorized observations from one local organization, use the existing backend configuration and run `python -m app.prediction.training export-local ORGANIZATION_UUID model-artifacts/observed.json`. The export is bounded and emits opaque token keys. It refuses non-loopback database settings and avoids account identities. An observed-data evaluation can run locally, but its output cannot activate runtime ML in this milestone.

To try the accepted demonstration after reviewing its metadata, set `QLS_SYNTHETIC_MODEL_ORGANIZATION` to the UUID of a fictional organization in an approved disposable loopback database and restart the development backend. Removing that environment setting and restarting returns to baseline mode. The mixed-demand artifact is rejected by the loader. Apply migration 0004 only to the approved local database before running the new code.

Package metadata showed Python 3.11 native Windows ARM64 wheels for scikit-learn 1.8.0, NumPy 2.4.0 and SciPy 1.17.0. This implementation avoids compiled training dependencies because two small Ridge models and JSON inference fit the problem. The review ran on Linux Python 3.11.9. Native Windows ARM64 execution and hosted behavior remain unverified.
