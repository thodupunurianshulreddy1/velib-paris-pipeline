{#- Small macros that hide the few places where BigQuery and DuckDB SQL differ. -#}

{# Local Paris wall-clock time (DATETIME in BigQuery, TIMESTAMP in DuckDB) from a UTC timestamp. #}
{% macro to_paris_time(ts) -%}
  {%- if target.type == 'bigquery' -%} datetime({{ ts }}, 'Europe/Paris')
  {%- else -%} timezone('Europe/Paris', {{ ts }})
  {%- endif -%}
{%- endmacro %}

{# 1 = Monday ... 7 = Sunday in both engines. #}
{% macro iso_weekday(local_ts) -%}
  {%- if target.type == 'bigquery' -%} mod(extract(dayofweek from {{ local_ts }}) + 5, 7) + 1
  {%- else -%} isodow({{ local_ts }})
  {%- endif -%}
{%- endmacro %}

{# Safe ratio: NULL instead of a division-by-zero error. #}
{% macro ratio(num, den) -%}
  ({{ num }}) * 1.0 / nullif({{ den }}, 0)
{%- endmacro %}

{# Name the schemas exactly as configured (velib_staging, velib_marts) instead of prefixing the target schema twice. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
  {%- if custom_schema_name is none -%} {{ target.schema }}
  {%- else -%} velib_{{ custom_schema_name | trim }}
  {%- endif -%}
{%- endmacro %}
