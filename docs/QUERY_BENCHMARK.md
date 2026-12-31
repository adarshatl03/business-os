# Query benchmark — E12-11

**Status:** local synthetic measurement, not a capacity claim. **Trace:** E12-11, US-12-03. Timings still measure `query_entity_records` and `search_record_lookups`; HTTP query and lookup routes now call those services. Full 100,000-row, multi-tenant, concurrent load remains E25-09 / E25-10 / X18.

## Environment

Measured on 2026-12-31 on Linux WSL2, 22 CPUs, PostgreSQL 16.6, `shared_buffers` 128MB, Python 3.14.4, Django 6.1.4. Database is local Compose Postgres on port 54329. Single process, warm cache after 20 warmup queries. Query rate limit was raised for the run. No concurrent virtual users.

## Fixture and mix

Command: `DJANGO_USE_OWNER_DB=1 DJANGO_SETTINGS_MODULE=config.settings_local apps/api/.venv/bin/python apps/api/manage.py benchmark_queries`

Synthetic tenant `query-benchmark` with 10,000 records, five fields (`title` indexed/searchable, `amount` indexed currency, `needed-on` indexed date, unindexed `notes`, searchable `status`). Half the rows are owned by the querying employee. Mix of 100 samples: 60% list, 15% title equality, 10% currency `gte`, 10% text search, 5% title sort. Lookup search used 100 `Acme` samples at page size 20.

## Results

First run, before mask reuse: overall query p95 **598.397 ms**; list p95 **598.397 ms**. Profiling showed `mask_record_data` re-resolved field permissions per field per row.

Optimization: `resolve_field_access_map` loads role assignments and field permissions once per field set, and `query_entity_records` reuses one readable-field set for the page.

Second run after that change:

| Class | p50 ms | p95 ms | p99 ms |
|---|---:|---:|---:|
| Overall mix | 21.128 | 28.076 | 30.339 |
| List | 20.171 | 24.121 | 25.173 |
| Title equality | 20.801 | 26.297 | 28.076 |
| Currency `gte` | 26.200 | 30.892 | 30.892 |
| Text search | 27.631 | 30.339 | 30.339 |
| Title sort | 21.093 | 22.877 | 22.877 |
| Lookup search | 13.810 | 17.237 | 21.454 |

These local library timings sit under the proposed 1 s grid target. They are not HTTP p95 evidence and do not replace E25 load tests.
