-- Grain: one station x weekday/weekend x local hour, over the last `lookback_days`.
-- Shows each station's daily rhythm (e.g. empties at 8am on weekdays, fills by 9am).
with f as (
    select * from {{ ref('fct_station_snapshots') }}
),

window_start as (
    select {{ days_before('max(local_date)', var('lookback_days')) }} as start_date from f
)

select
    f.station_id,
    f.day_type,
    f.local_hour,
    count(*) as observations,
    avg(f.bikes_available) as avg_bikes_available,
    avg(f.fill_rate) as avg_fill_rate,
    avg(case when f.is_empty then 1.0 else 0.0 end) as share_time_empty,
    avg(case when f.is_full then 1.0 else 0.0 end) as share_time_full
from f
cross join window_start as w
where f.local_date > w.start_date
group by 1, 2, 3
