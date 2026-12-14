-- Bikes + free docks should not exceed the station's stated capacity.
-- The live feed breaks this at a few dozen stations (by up to ~20 places), so it warns rather than fails:
-- the rows it returns are worth reporting, not a reason to stop the pipeline.
{{ config(severity='warn') }}

select
    f.station_id,
    f.snapshot_at,
    f.bikes_available,
    f.docks_available,
    f.capacity,
    f.bikes_available + f.docks_available - f.capacity as places_over_capacity
from {{ ref('fct_station_snapshots') }} as f
where f.bikes_available + f.docks_available > f.capacity
