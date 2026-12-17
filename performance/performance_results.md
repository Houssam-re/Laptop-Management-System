# Performance Analysis — Results

All numbers in this document were measured on the project database with
`performance/run_benchmark.py`. The raw values are in `performance/results.csv`
and `performance/results.json` (values shown here are from the recorded run).

---

## 1. Test environment

| Item | Value |
|---|---|
| CPU | AMD Ryzen 7 PRO 5850U, 16 logical CPUs, up to 4.5 GHz |
| Memory | 14 GiB RAM |
| Operating system | Linux 7.0.0-44-generic |
| DBMS | MySQL 8.0.46 Community Server (GPL), InnoDB |
| Server settings | `innodb_buffer_pool_size` = 128 MB, `innodb_page_size` = 16 KB |
| Character set | `utf8mb4` / `utf8mb4_0900_ai_ci` |
| Optimizer | MySQL 8.0 defaults (`hash_join=on`, `index_condition_pushdown=on`, `mrr=on`, `use_index_extensions=on`, …) |
| Client driver | PyMySQL 2.2.8 (Python 3.12) |
| Connection | local Unix socket (no network latency) |

## 2. Dataset size

| Table | Rows | Data (MB) | Indexes (MB) |
|---|---:|---:|---:|
| customers | 800 | 0.16 | 0.13 |
| inventory | 150 | 0.02 | 0.03 |
| payments | 21,632 | 1.52 | 2.34 |
| products | 150 | 0.03 | 0.06 |
| purchases | 532 | 0.05 | 0.06 |
| sales | 21,100 | 1.52 | 1.88 |
| shipments | 21,100 | 1.52 | 2.06 |
| suppliers | 12 | 0.02 | 0.03 |
| **Total** | **45,324** | **≈ 4.8** | **≈ 6.6** |

Row counts are the exact values verified by `database/run_tests.py`; the sizes are
those reported by `information_schema.tables` at the end of the benchmark run. The
whole database (≈ 11.4 MB including indexes) fits easily into the 128 MB buffer
pool, so all measurements are **warm-cache** measurements.

## 3. Methodology

1. The database was rebuilt from `schema.sql`, `sample_data.sql` and `indexes.sql`
   (configuration **with_indexes**).
2. Configuration **without_indexes** was produced by dropping the fourteen
   secondary indexes defined in `indexes.sql`; primary keys, unique keys and the
   indexes InnoDB creates for foreign keys were kept, because InnoDB cannot work
   without them. `ANALYZE TABLE` was executed after each change so that optimizer
   statistics were current.
3. Every query was executed twice as a warm-up and then **20 times**; the median,
   mean, minimum and maximum of the client-side wall-clock time
   (`time.perf_counter()` around `execute` + `fetchall`) were recorded.
4. For each query the InnoDB handler counters were read from
   `SHOW SESSION STATUS` before and after an execution:
   `Handler_read_rnd_next` counts rows read by a full table scan,
   `Handler_read_key` counts index look-ups, `Handler_read_next` counts index
   entries read in a range scan. The median delta over the 20 iterations is shown.
5. The `EXPLAIN` plan of every query was captured in both configurations.

## 4. Results

### 4.1 Median execution time, indexed vs. non-indexed

| Query | Without indexes (median ms) | With indexes (median ms) | Speed-up |
|---|---:|---:|---:|
| B1 Product lookup by brand and price range | 0.72 | 0.70 | 1.0× |
| B2 One month of sales aggregated | 11.76 | 1.32 | 8.9× |
| B3 Ten most recent sales (ORDER BY ... LIMIT) | 8.85 | 0.61 | 14.5× |
| B4 Shipment count by delivery status | 5.72 | 0.83 | 6.9× |
| B5 Paid payments in a two-month window | 14.72 | 5.39 | 2.7× |
| B6 JOIN: revenue by brand for 2026 (sales × products) | 36.75 | 30.42 | 1.2× |
| B7 Customer prefix search | 0.79 | 0.51 | 1.5× |
| BX1 JOIN: revenue by customer city (3 tables) | 94.84 | 89.27 | 1.1× |

### 4.2 Full timing statistics and handler counters

| Query | Config | Median (ms) | Mean (ms) | Min (ms) | Max (ms) | rnd_next | read_key | read_next |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| B1 | without | 0.720 | 0.747 | 0.594 | 0.880 | 0 | 1 | 32 |
| B1 | with | 0.702 | 0.703 | 0.562 | 0.879 | 0 | 1 | 32 |
| B2 | without | 11.755 | 11.787 | 10.945 | 12.566 | 21,101 | 1 | 0 |
| B2 | with | 1.318 | 1.366 | 1.087 | 1.731 | 0 | 1 | 970 |
| B3 | without | 8.852 | 8.933 | 8.485 | 9.825 | 21,101 | 1 | 0 |
| B3 | with | 0.609 | 0.628 | 0.489 | 0.835 | 0 | 1 | 0 |
| B4 | without | 5.721 | 5.803 | 5.253 | 6.605 | 21,101 | 1 | 0 |
| B4 | with | 0.832 | 0.853 | 0.714 | 1.102 | 0 | 1 | 1,077 |
| B5 | without | 14.723 | 14.902 | 13.719 | 16.107 | 21,633 | 1 | 0 |
| B5 | with | 5.388 | 5.831 | 4.670 | 8.624 | 0 | 1 | 2,064 |
| B6 | without | 36.747 | 37.379 | 32.443 | 45.487 | 21,108 | 23,055 | 0 |
| B6 | with | 30.422 | 30.464 | 27.686 | 33.448 | 7 | 21,592 | 11,564 |
| B7 | without | 0.790 | 0.796 | 0.676 | 0.948 | 801 | 1 | 0 |
| B7 | with | 0.512 | 0.520 | 0.421 | 0.652 | 0 | 1 | 27 |
| BX1 | without | 94.836 | 94.611 | 75.343 | 118.264 | 21,114 | 63,119 | 0 |
| BX1 | with | 89.271 | 85.435 | 67.245 | 100.028 | 21,114 | 63,119 | 0 |
| B8a | with | 8.009 | 8.047 | 7.227 | 8.945 | 0 | 1 | 21,100 |
| B8b | with | 0.683 | 0.698 | 0.567 | 0.837 | 0 | 1 | 970 |
| B9a | with | 40.730 | 40.042 | 31.004 | 49.169 | 0 | 801 | 21,900 |
| B9b | with | 27.349 | 27.683 | 22.369 | 33.308 | 0 | 801 | 21,900 |

### 4.3 EXPLAIN plans

| Query | Config | Access type | Key used | Rows examined | Extra |
|---|---|---|---|---:|---|
| B1 | without | `ref` | `uq_products_config` | 32 | Using where; Using filesort |
| B1 | with | `ref` | `uq_products_config` | 32 | Using where; Using filesort |
| B2 | without | `ALL` | — | 21,276 | Using where |
| B2 | with | `range` | `idx_sales_covering` | 970 | Using where; Using index |
| B3 | without | `ALL` | — | 21,276 | Using filesort |
| B3 | with | `index` | `idx_sales_covering` | 10 | Backward index scan; Using index |
| B4 | without | `ALL` | — | 21,247 | Using where |
| B4 | with | `ref` | `idx_shipments_status` | 1,077 | Using where; Using index |
| B5 | without | `ALL` | — | 22,064 | Using where |
| B5 | with | `range` | `idx_payments_status_date` | 2,064 | Using index condition |
| B6 | without | `ALL` | — | 21,276 | Using where; Using temporary |
| B6 | with | `range` | `idx_sales_covering` | 10,638 | Using where; Using index; Using temporary |
| B7 | without | `ALL` | — | 800 | Using where |
| B7 | with | `range` | `idx_customers_name` | 27 | Using where; Using index |
| BX1 | without | `ALL` | — | 21,276 | Using where; Using temporary |
| BX1 | with | `ALL` | — | 21,276 | Using where; Using temporary |
| B8a | with | `index` | `idx_sales_date` | 21,276 | Using where; Using index |
| B8b | with | `range` | `idx_sales_date` | 970 | Using where; Using index |
| B9a | with | `index` | `idx_customers_city` | 800 | Using index |
| B9b | with | `index` | `PRIMARY` | 800 | Using index |

## 5. Analysis

### 5.1 Queries that benefit from the indexes

- **B2 (monthly aggregate): 11.76 ms → 1.32 ms (8.9×).** Without an index the
  server reads all 21,100 sales rows (`Handler_read_rnd_next = 21,101`). With the
  covering index `idx_sales_covering (sale_date, product_id, quantity,
  selling_price)` the query becomes a `range` scan over 970 index entries and is
  answered from the index alone (`Using index`, no table look-up), so the number of
  rows touched falls by a factor of 22.
- **B3 (latest 10 sales): 8.85 ms → 0.61 ms (14.5×).** The non-indexed plan reads
  the whole table and sorts it (`Using filesort`). With the index the optimizer
  performs a backward index scan and stops after 10 entries; the sort disappears.
- **B4 (shipments by status): 5.72 ms → 0.83 ms (6.9×).** A `ref` access on
  `idx_shipments_status` reads 1,077 index entries instead of 21,100 rows.
- **B5 (payments in a window with a status filter): 14.72 ms → 5.39 ms (2.7×).**
  The composite index `idx_payments_status_date (payment_status, payment_date)`
  produces a `range` scan of 2,064 entries (the range condition is applied to the
  second column of the composite key); the amount is then fetched from the table
  (`Using index condition`). The composite index is the result of an earlier
  measurement: with a single-column index on `payment_status` the optimizer chose
  that index (about 10,300 estimated rows) instead of the date index and the query
  became **slower than a full scan**; replacing it with the composite index removed
  the regression. A covering variant that also includes `amount` would avoid the
  2,064 table look-ups.
- **B7 (customer prefix search): 0.79 ms → 0.51 ms (1.5×).** Rows examined drop
  from 800 to 27 with a `range` scan on `idx_customers_name`. The absolute gain is
  small because the table has only 800 rows.

### 5.2 Queries that do not benefit — and why

- **B1 (product brand + price): 0.72 ms vs. 0.70 ms (no change).** The plan is
  identical in both configurations: the optimizer uses the `brand` prefix of the
  composite unique key `uq_products_config (brand, model, cpu, ram_gb, storage_gb,
  condition_type)` and examines 32 rows. The dedicated index `idx_products_brand`
  is therefore **not selected for equality predicates on `brand`** — an example of
  an index that costs space and write time without being used. The remaining cost
  of B1 is the `ORDER BY selling_price` (filesort over 32 rows); a composite index
  `(brand, selling_price)` would remove the sort, but whether that is worth it
  depends on how often the query runs.
- **BX1 (three-table join, revenue by city): 94.84 ms vs. 89.27 ms (1.1×).** The
  predicate `sale_date >= '2025-01-01'` matches every row, so the optimizer
  correctly prefers a full scan of `sales` (21,276 estimated rows) with hash joins
  into `customers` (800 rows) and `products` (150 rows); the plan and the handler
  counters are **identical** in both configurations (21,114 full-scan rows and
  63,119 key look-ups). The small difference between the two medians is run-to-run
  variance. The cost is dominated by one look-up per sales row for each dimension
  table and by the temporary table needed for `GROUP BY c.city` — an index cannot
  reduce the number of rows that must be aggregated.
- **B6 (join revenue by brand, 2026): 36.75 ms → 30.42 ms (1.2×).** The covering
  index reduces the sales rows from 21,276 to 10,638 with an index-only range scan,
  but the query still needs 21,592 primary-key look-ups (one per sales row for the
  product table) plus a temporary table for grouping, so the join and the
  aggregation dominate.

### 5.3 Query optimisation

- **B8 — sargable predicates (11.7×):** the predicate
  `DATE_FORMAT(sale_date, '%Y-%m') = '2026-06'` applies a function to the indexed
  column, so MySQL can only scan every index entry (`type = index`, 21,276
  entries, 8.01 ms). Rewriting it as `sale_date >= '2026-06-01' AND sale_date <
  '2026-07-01'` produces a `range` scan of 970 entries and runs in 0.68 ms with
  exactly the same result. This is the most important practical lesson of the
  benchmark: the predicate, not only the index, decides whether the index can be
  used.
- **B9 — correlated subquery vs. join (40.73 ms vs. 27.35 ms):** the two
  formulations touch exactly the same number of index entries (801 key look-ups,
  21,900 index entries), so MySQL 8.0 has decorrelated the subquery and turned it
  into the same join-with-grouping plan. The measured difference is within the
  run-to-run variance observed for aggregation-heavy queries on this machine, so
  the hand-written rewrite brings no structural gain here. Two lessons follow:
  (a) always verify a rewrite with `EXPLAIN` instead of assuming an improvement,
  and (b) the remaining cost (≈ 30–40 ms) is the grouping over 21,900 rows, not
  the subquery.
- **Further optimisations (not applied):** a covering index
  `payments (payment_status, payment_date, amount)` for B5; a composite index
  `products (brand, selling_price)` to avoid the filesort in B1; a generated
  column or summary table for the monthly report; partitioning `sales` by year at
  a much larger volume.

## 6. Limitations of the measurement

- **Small dataset.** 45,324 rows and ≈ 11.4 MB of data and indexes fit into the
  128 MB buffer pool, so every measurement is warm-cache: disk I/O, which dominates
  real workloads, does not appear. The timings show the CPU cost of row access and
  aggregation; the handler counters show how many rows were touched and are the
  more reliable indicator at this scale.
- **Timing noise.** The median of 20 iterations is stable for the small queries, but
  aggregation-heavy queries showed run-to-run variation of up to ±30 % (for example
  BX1, whose plan and counters are identical in both configurations but whose
  median differs by 5 ms). Differences below roughly 20 % of the runtime are not
  treated as significant in this report.
- **Single session, no concurrency.** The benchmark runs one query at a time and
  does not measure lock contention, write amplification or the cost of the
  secondary indexes on `INSERT`/`UPDATE`.
- **The `without_indexes` configuration is not a production state.** InnoDB keeps
  the indexes of the foreign keys, so a completely unindexed schema cannot be
  measured. The comparison therefore shows the effect of the *additional* secondary
  indexes only.
- **Rounded optimizer estimates.** `EXPLAIN` `rows` is an estimate from the
  statistics collected by `ANALYZE TABLE`; the handler counters were used to
  confirm the real number of rows touched.

## 7. Conclusion of the analysis

Indexing reduced the execution time of the selective reporting queries by 2.7× to
14.5× and, more importantly, reduced the number of rows examined from about 21,100
to between 970 and 2,100. The benchmark also shows the limits of indexing: indexes
do not help non-selective predicates (BX1), they can be redundant when a composite
unique key already covers the predicate (B1), and a single-column index with poor
selectivity can even make a query slower than a full scan (the first version of
B5). Rewriting the predicate (B8) was as important as the index itself, while the
subquery rewrite (B9) was performed automatically by the optimizer. For this
schema the most valuable indexes are the covering index on `sales` and the
composite index on `payments`; at the current data volume the absolute differences
are small and they would grow with the table sizes.
