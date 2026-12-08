from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from psycopg import Connection
from pydantic import BaseModel

from ..engine.models import MissingRecord

ReportingZone = Literal["UTC", "Asia/Kolkata", "America/New_York", "Europe/London"]


class CatalogChoice(BaseModel):
    id: UUID
    name: str
    branch_id: UUID | None = None


class Metrics(BaseModel):
    issued: int
    completed: int
    cancelled: int
    no_show: int
    waiting: int
    in_service: int
    called: int
    wait_samples: int
    wait_avg: float | None
    wait_median: float | None
    wait_p90: float | None
    wait_max: float | None
    duration_samples: int
    duration_avg: float | None
    duration_median: float | None
    workload_seconds: float | None
    observations: int
    baseline_labels: int
    prediction_labels: int
    baseline_mae: float | None
    prediction_mae: float | None
    paired_baseline_mae: float | None


class Breakdown(Metrics):
    key: str | None


class Analytics(BaseModel):
    start: date
    end: date
    timezone: str
    summary: Metrics
    arrivals: list[Breakdown]
    hours: list[Breakdown]
    weekdays: list[Breakdown]
    services: list[Breakdown]
    branches: list[Breakdown]
    counters: list[Breakdown]
    models: list[Breakdown]
    catalog: dict[str, list[CatalogChoice]]
    model: dict | None


METRICS = """
    count(*) AS issued,
    count(*) FILTER (WHERE status='completed') AS completed,
    count(*) FILTER (WHERE status='cancelled') AS cancelled,
    count(*) FILTER (WHERE status='no_show') AS no_show,
    count(*) FILTER (WHERE status='waiting') AS waiting,
    count(*) FILTER (WHERE status='in_service') AS in_service,
    count(*) FILTER (WHERE status='called') AS called,
    count(wait_seconds) AS wait_samples, avg(wait_seconds) AS wait_avg,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY wait_seconds) AS wait_median,
    percentile_cont(0.9) WITHIN GROUP (ORDER BY wait_seconds) AS wait_p90,
    max(wait_seconds) AS wait_max,
    count(duration) AS duration_samples, avg(duration) AS duration_avg,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY duration) AS duration_median,
    sum(duration) AS workload_seconds,
    count(observed_id) AS observations,
    count(baseline_error) AS baseline_labels, count(prediction_error) AS prediction_labels,
    avg(baseline_error) AS baseline_mae, avg(prediction_error) AS prediction_mae,
    avg(baseline_error) FILTER (WHERE prediction_error IS NOT NULL) AS paired_baseline_mae
"""

QUERY = f"""
WITH facts AS (
    SELECT t.*,
           t.created_at AT TIME ZONE %(zone)s AS local_arrival,
           CASE WHEN t.called_at >= t.created_at
                THEN extract(epoch FROM t.called_at - t.created_at)::float8 END AS wait_seconds,
           CASE WHEN t.status='completed' AND ss.duration_seconds >= 0
                     AND ss.duration_seconds < 'Infinity'::float8
                THEN ss.duration_seconds END AS duration,
           obs.token_id AS observed_id, obs.baseline_seconds, obs.predicted_seconds, obs.model_version
    FROM tokens t LEFT JOIN service_sessions ss ON ss.token_id=t.id
    LEFT JOIN wait_observations obs ON obs.token_id=t.id
    WHERE t.organization_id=%(org)s
      AND t.created_at >= (%(start)s::timestamp AT TIME ZONE %(zone)s)
      AND t.created_at < ((%(end)s::date + 1)::timestamp AT TIME ZONE %(zone)s)
      AND (%(branch)s::uuid IS NULL OR t.branch_id=%(branch)s)
      AND (%(service)s::uuid IS NULL OR t.service_id=%(service)s)
      AND (%(counter)s::uuid IS NULL OR t.counter_id=%(counter)s)
), cohort AS (
    SELECT *, abs(wait_seconds - baseline_seconds) AS baseline_error,
           abs(wait_seconds - predicted_seconds) AS prediction_error,
           local_arrival::date AS day, extract(hour FROM local_arrival)::int AS hour,
           extract(isodow FROM local_arrival)::int AS weekday
    FROM facts
), report AS (
    SELECT CASE
               WHEN grouping(day)=0 THEN 'arrivals'
               WHEN grouping(hour)=0 THEN 'hours'
               WHEN grouping(weekday)=0 THEN 'weekdays'
               WHEN grouping(service_id)=0 THEN 'services'
               WHEN grouping(branch_id)=0 THEN 'branches'
               WHEN grouping(counter_id)=0 THEN 'counters'
               WHEN grouping(model_version)=0 THEN 'models'
               ELSE 'summary' END AS group_name,
           coalesce(day::text, hour::text, weekday::text, service_id::text, branch_id::text,
                    counter_id::text, model_version) AS key, {METRICS}
    FROM cohort GROUP BY GROUPING SETS ((), (day), (hour), (weekday), (service_id), (branch_id),
                                      (counter_id), (model_version))
), ranked AS (
    SELECT *, row_number() OVER (PARTITION BY group_name ORDER BY issued DESC, key) AS rank FROM report
)
SELECT * FROM ranked WHERE group_name='arrivals' OR rank <= 50
ORDER BY group_name, CASE WHEN group_name='arrivals' THEN key END, rank
"""


def analytics(conn: Connection, org: UUID, zone: ReportingZone, days: int, start: date | None,
              end: date | None, branch: UUID | None, service: UUID | None, counter: UUID | None,
              model: dict | None) -> Analytics:
    if (start is None) != (end is None):
        raise HTTPException(422, "Provide both start and end dates.")
    if start is None:
        end = conn.execute("SELECT (now() AT TIME ZONE %s)::date AS today", (zone,)).fetchone()["today"]
        start = end - timedelta(days=days - 1)
    if end < start or (end - start).days >= 90 or start.year < 2000 or end.year >= 9999:
        raise HTTPException(422, "Select an ordered date range of at most 90 days.")
    filters = {"org": org, "branch": branch, "service": service, "counter": counter}
    if not conn.execute(
        """SELECT
               (%(branch)s::uuid IS NULL OR EXISTS(SELECT 1 FROM branches WHERE id=%(branch)s AND organization_id=%(org)s))
           AND (%(service)s::uuid IS NULL OR EXISTS(
                   SELECT 1 FROM services s JOIN branches b ON b.id=s.branch_id
                   WHERE s.id=%(service)s AND b.organization_id=%(org)s
                     AND (%(branch)s::uuid IS NULL OR b.id=%(branch)s)))
           AND (%(counter)s::uuid IS NULL OR EXISTS(
                   SELECT 1 FROM counters c JOIN branches b ON b.id=c.branch_id
                   WHERE c.id=%(counter)s AND b.organization_id=%(org)s
                     AND (%(branch)s::uuid IS NULL OR b.id=%(branch)s)
                     AND (%(service)s::uuid IS NULL OR EXISTS (
                         SELECT 1 FROM services s WHERE s.id=%(service)s AND s.branch_id=c.branch_id
                     )))) AS valid""", filters,
    ).fetchone()["valid"]:
        raise MissingRecord("Analytics filter not found in this scope.")
    catalog = {}
    for name, table in (("branches", "branches"), ("services", "services"), ("counters", "counters")):
        query = ("SELECT id,name FROM branches WHERE organization_id=%s ORDER BY name,id LIMIT 500"
                 if table == "branches" else
                 f"""SELECT c.id,c.name,c.branch_id FROM {table} c JOIN branches b ON b.id=c.branch_id
                     WHERE b.organization_id=%s ORDER BY c.name,c.id LIMIT 500""")
        catalog[name] = [CatalogChoice(**row) for row in conn.execute(query, (org,))]
    report: dict[str, list[Breakdown]] = {key: [] for key in (
        "summary", "arrivals", "hours", "weekdays", "services", "branches", "counters", "models",
    )}
    for row in conn.execute(QUERY, {**filters, "zone": zone, "start": start, "end": end}):
        group = row.pop("group_name")
        report[group].append(Breakdown(**row))
    summary = report.pop("summary")[0]
    report["counters"] = [row for row in report["counters"] if row.key is not None]
    return Analytics(start=start, end=end, timezone=zone, summary=summary, catalog=catalog, model=model, **report)
