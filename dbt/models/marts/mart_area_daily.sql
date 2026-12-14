-- Grain: one arrondissement/commune per local day. Answers "where do riders hit empty or full stations?"
with f as (
    select * from {{ ref('fct_station_snapshots') }}
),

d as (
    select station_id, area_code, area_name, departement, is_paris from {{ ref('dim_station') }}
)

select
    d.area_code,
    d.area_name,
    d.departement,
    d.is_paris,
    f.local_date,
    count(distinct f.station_id) as stations_observed,
    count(*) as observations,
    avg(case when f.is_empty then 1.0 else 0.0 end) as share_time_empty,
    avg(case when f.is_full then 1.0 else 0.0 end) as share_time_full,
    avg(f.fill_rate) as avg_fill_rate,
    avg(f.bikes_available) as avg_bikes_available,
    {{ ratio('sum(f.ebike_available)', 'sum(f.bikes_available)') }} as ebike_share
from f
inner join d on f.station_id = d.station_id
group by 1, 2, 3, 4, 5
