-- Grain: one station. Ranks stations by how often riders find them unusable
-- (empty or full) over the last `lookback_days`.
with f as (
    select * from {{ ref('fct_station_snapshots') }}
),

window_start as (
    select {{ days_before('max(local_date)', var('lookback_days')) }} as start_date from f
),

per_station as (
    select
        f.station_id,
        count(*) as observations,
        avg(case when f.is_empty then 1.0 else 0.0 end) as share_time_empty,
        avg(case when f.is_full then 1.0 else 0.0 end) as share_time_full,
        avg(f.fill_rate) as avg_fill_rate
    from f
    cross join window_start as w
    where f.local_date > w.start_date and f.is_installed
    group by 1
    having count(*) >= {{ var('min_observations') }}
)

select
    d.station_id,
    d.station_code,
    d.station_name,
    d.area_name,
    d.is_paris,
    d.capacity,
    d.latitude,
    d.longitude,
    p.observations,
    p.share_time_empty,
    p.share_time_full,
    p.share_time_empty + p.share_time_full as share_time_unusable,
    p.avg_fill_rate,
    case
        when p.share_time_empty >= 2 * p.share_time_full and p.share_time_empty > 0 then 'mostly empty'
        when p.share_time_full >= 2 * p.share_time_empty and p.share_time_full > 0 then 'mostly full'
        when p.share_time_empty + p.share_time_full > 0 then 'both'
        else 'balanced'
    end as problem_type,
    rank() over (order by p.share_time_empty + p.share_time_full desc) as unusable_rank
from per_station as p
inner join {{ ref('dim_station') }} as d on p.station_id = d.station_id
