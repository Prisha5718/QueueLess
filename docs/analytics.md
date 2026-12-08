# Administrator analytics

Open **Analytics** in the private administrator workspace. Choose Today or the last 7, 30, or 90 days. A custom inclusive range may span up to 90 calendar days. Reporting defaults to UTC and can use Asia/Kolkata, America/New_York, or Europe/London. PostgreSQL converts local midnight boundaries to UTC, including daylight saving transitions. Inactive catalog entries remain reportable.

All historical figures use the **arrival cohort**. A token is included if its creation timestamp falls in the selected calendar period and it matches the organization and selected filters. The counters filter limits the cohort to tokens attributable to that counter, so never-called arrivals normally drop out. Waiting, called and in-service counts reflect current states in that cohort. Outcomes use all issued tokens as the denominator. The interface suppresses rates below five issued tokens and does not imply that an unfinished cohort has reached its final rate.

Actual wait is creation to first call. A cancelled or no-show token contributes only if it had already been called. Missing or invalid intervals are excluded. Service durations use completed service sessions. Counter workload sums recorded service seconds and completed services. Operating-time history is insufficient for utilization. Daily arrival totals and arrival-hour or weekday buckets use the reporting timezone. Demand highlights name the leading service and hour when there are at least five arrivals. They describe observations and have no causal or staffing implication.

The API uses a repeatable-read Postgres transaction without the queue writer lock, validates tenant and catalog scope, and groups aggregates in SQL. Migration 0004 adds the organization/creation index. Time buckets are bounded by date range. Ranked breakdowns show up to 50 results each, and selector lists show up to 500 entries per catalog type. Historical charts refresh only when explicitly requested. Staff SSE continues separately. Analytics returns aggregates and catalog labels without token identifiers or contact information.

Observed prediction error uses the stored prediction-time estimates. Reports include the number of baseline and ML labels and a paired baseline MAE on the same labeled ML observations. Never-called and pre-call cancelled tokens have no actual wait label. This creates selection bias if customers with longer waits cancel disproportionately.

## Local measurements

Seven sequential 90-day aggregate requests over 10,000 fictional cancelled token rows on disposable local PostgreSQL took a median 28.3 ms (26.4–35.0 ms). This measured query work, connection setup and response-model construction in Python. It excluded browser and network overhead and used one service with no populated session durations. This is a development measurement, not a production capacity estimate.

The service and counter filters must belong to the same branch when selected together. Their current eligibility mapping is not required for historical attribution because assignments can change after service. Closure tests cover the 23-hour spring transition and repeated 01:00 interval on the 25-hour fall transition in America/New_York.
