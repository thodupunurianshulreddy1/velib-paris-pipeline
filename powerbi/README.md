# Power BI report

Power BI Desktop runs only on Windows. On a Mac, use **Power BI on the web**
([app.powerbi.com](https://app.powerbi.com)) and sign in with a school or work account
(a personal Gmail/Outlook address is not accepted).

## 1. Get the data

Download the latest `velib-marts-*` artifact from the **Daily station refresh** workflow run
(GitHub → Actions → the latest green run → Artifacts). It contains:

| File | Grain | Use it for |
|---|---|---|
| `dim_station.csv` | one row per station | map, slicers (arrondissement/commune, Paris vs suburbs) |
| `mart_area_daily.csv` | area × day | trend of empty/full time by arrondissement |
| `mart_station_hourly.csv` | station × weekday/weekend × hour | the daily rhythm heatmap |
| `mart_problem_stations.csv` | one row per station | ranked table of stations riders find unusable |

In Power BI web: **Create → Upload a file → Excel or CSV**, once per file, all into the same
semantic model. Then in **Model view** create the relationships:

- `dim_station[station_id]` 1 → * `mart_station_hourly[station_id]`
- `dim_station[station_id]` 1 → 1 `mart_problem_stations[station_id]`
- `mart_area_daily` stands alone (it is already aggregated by area).

## 2. Measures (DAX)

Paste these in **Model view → New measure**:

```DAX
Stations = DISTINCTCOUNT ( dim_station[station_id] )

% time empty =
    AVERAGEX ( mart_area_daily, mart_area_daily[share_time_empty] )

% time full =
    AVERAGEX ( mart_area_daily, mart_area_daily[share_time_full] )

% time unusable = [% time empty] + [% time full]

E-bike share =
    AVERAGEX ( mart_area_daily, mart_area_daily[ebike_share] )

Avg fill rate (hourly) =
    AVERAGE ( mart_station_hourly[avg_fill_rate] )
```

Format the percentage measures as **Percentage, 1 decimal**.

## 3. Report layout (one page)

1. **Title row:** card visuals for `Stations`, `% time empty`, `% time full`, `E-bike share`.
2. **Map** (Azure Map visual) from `dim_station` latitude/longitude, bubble colour = `mart_problem_stations[share_time_unusable]`.
3. **Bar chart:** `mart_area_daily[area_name]` by `% time unusable`, top 15, sorted descending.
4. **Heatmap:** matrix with `mart_station_hourly[local_hour]` on columns, `day_type` on rows,
   `Avg fill rate (hourly)` as values, conditional formatting on background colour.
5. **Table:** `mart_problem_stations` top 20 by `unusable_rank`, with `station_name`, `area_name`, `problem_type`.
6. **Slicers:** `dim_station[is_paris]`, `dim_station[area_name]`.

Export a screenshot to `docs/powerbi_report.png` and it will show in the main README.
