.PHONY: install test lint local dbt export clean

DUCKDB ?= $(CURDIR)/velib.duckdb
export VELIB_DUCKDB_PATH := $(DUCKDB)
export DBT_PROFILES_DIR := $(CURDIR)/dbt

install:            ## Install the package, dev tools and dbt
	pip install -e ".[dev,bigquery]" -r requirements-dbt.txt

test:               ## Unit tests
	pytest -q

lint:
	ruff check src tests scripts && ruff format --check src tests scripts

local:              ## Pull the live feeds once into a local DuckDB file
	python -m velib.ingest all

dbt:                ## Build and test the dbt models on the local DuckDB file
	cd dbt && dbt build

export:             ## Write the marts to exports/*.csv
	python -m velib.export --out exports

clean:
	rm -rf dbt/target dbt/logs exports/*.csv $(DUCKDB)
