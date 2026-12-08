# Offline waiting-time evaluation

The prediction estimates time from joining to first call. The two cohorts below are fictional simulations. They provide an implementation check and show where the heuristic and fitted model differ.

The generator drives the existing queue engine with four independent fictional organization queues, configured durations of 4, 7, 11 and 14 minutes, two to four counters, randomized lognormal service times, counter pauses, cancellations, no-shows and dispatch latency. Mixed demand alternates peak and off-peak arrival rates. Quiet demand uses sparse arrivals and a separately defined steady dispatch-delay range. Each cohort uses 3,600 scheduled arrivals. Never-called tokens are censored and omitted from training. Features are captured before each simulated join.

Observations are ordered chronologically and split at the 60% and 80% observation cutoffs. The train and validation partitions exclude labels that did not exist before the next cutoff. Each token contributes at most one row. Feature scaling is fitted on training rows only. Ridge strengths of 1, 10 and 100 are compared on validation MAE. The same validation set chooses the candidate before the test partition is scored. Test rows get either a model estimate or the original operational baseline, using the same range and output checks as runtime. No preprocessing or candidate selection fits test outcomes. Independent service clocks start on the same date, so the chronological holdout does not establish generalization to unseen organizations.

| Fictional cohort | Seed | Labeled | Train | Validation | Test | ML coverage on test |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mixed | 2026 | 3,250 | 1,673 | 327 | 650 | 82.2% |
| Quiet | 3018 | 3,538 | 2,121 | 708 | 708 | 100.0% |

| Cohort | Estimator | MAE (min) | RMSE (min) | Median absolute (min) | P90 absolute (min) | Signed bias (min) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Mixed | Existing engine | 22.808 | 29.662 | 17.364 | 50.350 | -5.492 |
| Mixed | Ridge | 30.085 | 36.626 | 28.359 | 61.368 | -17.894 |
| Mixed | Ridge + interactions | 23.950 | 30.787 | 20.433 | 54.456 | -13.238 |
| Quiet | Existing engine | 1.955 | 2.364 | 1.719 | 2.430 | -1.717 |
| Quiet | Ridge | 0.944 | 1.505 | 0.584 | 2.199 | -0.114 |
| Quiet | Ridge + interactions | 0.902 | 1.512 | 0.537 | 2.051 | -0.098 |

The interaction model uses four fixed queue and counter transformations alongside the six base features. Validation selected it in both cohorts. **Mixed-demand activation was rejected.** The model missed the MAE, RMSE and bias gates. It also underperformed for the highest-duration fictional service and on short queues. **Quiet activation was accepted for an isolated synthetic demonstration only.** Its test cohort includes only three long-queue examples, so its performance in congestion remains uncertain. In observed operation the baseline remains active.

Reproduce the two reports using the [training commands](ml-prediction.md). The CLI emits per-scenario errors, including short and long queues. Testing against authorized data from later time windows, different organizations and changing counter schedules is needed before considering real use.

## Closure audit of evaluation populations

The original candidate selection, regularization strengths, split, seeds and quality thresholds were preserved. Validation chose each candidate's regularization strength and then selected the interaction model. The final test set supplied a one-time accept or reject decision for that frozen selection. The closure replay adds reporting on the same held-out rows. It does not supply a second independent test, trigger a new selection, or retune the acceptance policy. Evaluate any future change on newly reserved data.

All values below are MAE / RMSE in minutes. “Covered” means inference returned a finite, in-bounds prediction. Within each covered comparison, ML and baseline use identical rows. Across all eligible rows, the modeled policy uses the original baseline on uncovered rows.

| Cohort and candidate | Covered / eligible | ML-only on covered | Baseline on same covered rows | ML with fallback, all eligible | Baseline, all eligible |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mixed, Ridge | 535 / 650 (82.3%) | 29.932 / 36.574 | 21.091 / 27.872 | 30.085 / 36.626 | 22.808 / 29.662 |
| Mixed, Ridge + interactions | 534 / 650 (82.2%) | 22.359 / 29.155 | 20.969 / 27.700 | 23.950 / 30.787 | 22.808 / 29.662 |
| Quiet, Ridge | 708 / 708 (100%) | 0.944 / 1.505 | 1.955 / 2.364 | 0.944 / 1.505 | 1.955 / 2.364 |
| Quiet, Ridge + interactions | 708 / 708 (100%) | 0.902 / 1.512 | 1.955 / 2.364 | 0.902 / 1.512 | 1.955 / 2.364 |

The gate and its per-slice check compare the fallback-inclusive policy to the baseline on the same eligible rows in each slice. The additional paired slice results are diagnostic and leave the decision unchanged. Mixed demand still fails, even when the comparison is limited to covered rows. Quiet demand remains eligible for a local synthetic demonstration only.

Milestone 9 retained the evaluated candidates, data and thresholds. The hosted settings validator rejects a synthetic-model configuration. Observed real-data evaluation remains pending.
