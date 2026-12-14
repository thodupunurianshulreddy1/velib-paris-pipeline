select
    station_id,
    station_code,
    station_name,
    latitude,
    longitude,
    capacity,
    coalesce(area_code, 'unknown') as area_code,
    coalesce(area_name, 'Unknown') as area_name,
    departement,
    coalesce(is_paris, false) as is_paris,
    area_match,
    snapshot_at as information_snapshot_at
from {{ source('velib_raw', 'raw_station_information') }}
