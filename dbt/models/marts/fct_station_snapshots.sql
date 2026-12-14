-- Grain: one station at one 15-minute poll. The base fact every mart aggregates from.
with status as (
    select * from {{ ref('stg_station_status') }}
),

stations as (
    select station_id, capacity from {{ ref('dim_station') }}
),

localised as (
    select
        status.*,
        {{ to_paris_time('status.snapshot_at') }} as snapshot_local
    from status
)

select
    l.station_id,
    l.snapshot_at,
    l.snapshot_local,
    cast(l.snapshot_local as date) as local_date,
    extract(hour from l.snapshot_local) as local_hour,
    {{ iso_weekday('l.snapshot_local') }} as iso_weekday,
    case when {{ iso_weekday('l.snapshot_local') }} >= 6 then 'weekend' else 'weekday' end as day_type,
    l.bikes_available,
    l.mechanical_available,
    l.ebike_available,
    l.docks_available,
    s.capacity,
    l.is_installed,
    l.is_renting,
    l.is_returning,
    -- A rider can't take a bike here.
    (l.is_renting and l.bikes_available = 0) as is_empty,
    -- A rider can't return a bike here.
    (l.is_returning and l.docks_available = 0) as is_full,
    (l.is_installed and l.is_renting and l.is_returning) as is_in_service,
    {{ ratio('l.bikes_available', 'l.bikes_available + l.docks_available') }} as fill_rate
from localised as l
left join stations as s on l.station_id = s.station_id
