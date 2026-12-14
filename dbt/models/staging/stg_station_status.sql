-- One observation per station per poll. If the same feed snapshot was loaded twice
-- (e.g. a retried job), keep only the first load.
with source as (
    select * from {{ source('velib_raw', 'raw_station_status') }}
),

ranked as (
    select
        *,
        row_number() over (partition by station_id, snapshot_at order by ingested_at) as load_rank
    from source
)

select
    station_id,
    snapshot_at,
    ingested_at,
    last_reported_at,
    bikes_available,
    mechanical_available,
    ebike_available,
    docks_available,
    is_installed,
    is_renting,
    is_returning
from ranked
where load_rank = 1
