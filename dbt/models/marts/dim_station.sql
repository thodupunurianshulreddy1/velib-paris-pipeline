-- One row per Vélib' station, with the arrondissement (Paris) or commune (suburbs) it belongs to.
select
    station_id,
    station_code,
    station_name,
    latitude,
    longitude,
    capacity,
    area_code,
    area_name,
    departement,
    is_paris,
    area_match,
    information_snapshot_at
from {{ ref('stg_station_information') }}
