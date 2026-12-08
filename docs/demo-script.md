# QueueLess presentation and demo

## 30 seconds

QueueLess makes a walk-in line visible on your phone. A customer takes a digital token and sees their position. An assigned operator calls the next eligible customer, and the administrator sees historical demand and service outcomes. The system combines transactional FIFO dispatch, scoped authentication, live updates, and a measured prediction fallback.

## Two minutes

1. Explain the physical waiting problem and the three roles.
2. Show the digital ticket and how an expected-token check prevents a stale dispatch.
3. Sketch a write, commit, SSE signal and authoritative snapshot.
4. Explain the first-call analytics cohort and how the mixed-demand model failed its release gate.

## Five-minute demo

- **0:00–1:00** Open the local landing page and salon demo. Join and inspect position and ETA.
- **1:00–2:00** Use the college simulator to call and begin service from an eligible counter. Complete the same token.
- **2:00–3:30** In an approved fictional local setup, display the customer ticket, operator workspace and live updates. Complete a service and view the notification and history entry.
- **3:30–4:30** Open administrator analytics. Filter by branch and compare arrivals and service time. Describe workload rather than utilization.
- **4:30–5:00** Show the offline evaluation. The baseline stays active for ordinary use, and the quiet model is a local demonstration.

## Ten-minute discussion

| Time | Topic |
| --- | --- |
| 0:00–2:00 | The user problem and the three roles |
| 2:00–4:00 | System, schema, Auth and tenant boundaries |
| 4:00–6:00 | FIFO, transaction locking, SSE and notifications |
| 6:00–8:00 | Analytics, observations, validation and baseline comparison |
| 8:00–10:00 | Local verification, bottlenecks, deployment gates and next steps |

If live role credentials are unavailable, use the [fictional screenshot gallery](screenshots.md) and the two local public demos. Do not share a privileged account. No hosted demo or recording is required for this presentation.
