# Performance Analysis — Results

All numbers in this document were measured on the project database with
`performance/run_benchmark.py`. The raw values are in `performance/results.csv`
and `performance/results.json`.

---

## 1. Test environment

| Item | Value |
|---|---|
| CPU | AMD Ryzen 7 PRO 5850U, 16 logical CPUs, 4.5 GHz max |
| Memory | 14 GiB RAM (8 GB available at test time) |
| Operating system | Linux 7.0.0-44-generic |
| DBMS | MySQL 8.0.46 Community Server (GPL), InnoDB |
| Server settings | `innodb_buffer_pool_size` = 128 MB, `innodb_page_size` = 16 KB |
| Character set | `utf8mb4` / `utf8mb4_0900_ai_ci` |
| Optimizer | MySQL 8.0 default switches (`hash_join=on`, `index_condition_pushdown=on`, `mrr=on`, …) |
| Client driver | PyMySQL 2.2.8 (Python 3.12) |
| Server location | local Unix socket (no network latency) |

## 2. Dataset size

| Table | Rows | Data (MB) | Indexes (MB) |
|---|---:|---:|---:|
| customers | 800 | 0.16 | 0.13 |
| inventory | 150 | 0.02 | 0.03 |
| payments | 21,605 | 1.52 | 2.28 |
| products | 150 | 0.02 | 0.06 |
| purchases | 505 | 0.05 | 0.06 |
| sales | 21,100 | 1.52 | 1.86 |
| shipments | 21,100 | 1.52 | 2.06 |
| suppliers | 12 | 0.02 | 0.03 |
| **Total** | **44,272** | **≈ 4.8** | **≈ 6.5** |

(The row counts are the exact values verified by `database/run_tests.py`; the sizes
are those reported by `information_schema.tables` at the end of the benchmark run.)

The whole database (≈ 11.3 MB with indexes) fits easily into the 128 MB buffer pool,
so all measurements are warm-cache measurements.

## 3. Methodology

1. The database was rebuilt from `schema.sql`, `sample_data.sql` and `indexes.sql`
   (configuration **with_indexes**).
2. Configuration **without_indexes** was produced by dropping the fourteen
   secondary indexes of `indexes.sql`; primary keys, unique keys and the indexes
   InnoDB creates for foreign keys were kept, because they cannot be removed in
   InnoDB. `ANALYZE TABLE` was executed after each change so that the optimizer
   statistics were up to date.
3. Every query was executed twice as a warm-up and then **20 times**; the median,
   mean, minimum and maximum of the client-side wall-clock time
   (`time.perf_counter()` around `execute` + `fetchall`) were recorded.
4. For each query the InnoDB handler counters (`Handler_read_key`,
   `Handler_read_next`, `Handler_read_rnd_next`, `Handler_read_first`) were read
   from `SHOW SESSION STATUS` before and after one execution; the median delta is
   reported. `Handler_read_rnd_next` counts rows read by a full table scan,
   `Handler_read_key` counts index look-ups and `Handler_read_next` counts index
   entries read in a range scan.
5. The `EXPLAIN` plan of every query was captured in both configurations.

## 4. Results

### 4.1 Median execution time, indexed vs. non-indexed

| Query | Without indexes (median ms) | With indexes (median ms) | Speed-up |
|---|---:|---:|---:|
| B1 Product lookup by brand and price range | 0.708 | 0.868 | 0.8× |
| B2 One month of sales aggregated | 12.841 | 1.811 | 7.1× |
| B3 Ten most recent sales (ORDER BY ... LIMIT) | 9.706 | 0.545 | 17.8× |
| B4 Shipment count by delivery status | 7.999 | 0.997 | 8.0× |
| B5 Paid payments in a two-month window | 23.552 | 6.022 | 3.9× |
| B6 JOIN: revenue by brand for 2026 (sales × products) | 43.236 | 34.663 | 1.2× |
| B7 Customer prefix search | 0.911 | 0.661 | 1.4× |
| BX1 JOIN: revenue by customer city (3 tables) | 102.356 | 110.901 | 0.9× |

### 4.2 Full timing statistics and handler counters

| Query | Config | Median (ms) | Mean (ms) | Min (ms) | Max (ms) | rnd_next | read_key | read_next |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| B1 | without | 0.708 | 0.751 | 0.637 | 1.030 | 0 | 1 | 32 |
| B1 | with | 0.868 | 0.879 | 0.629 | 1.152 | 0 | 1 | 32 |
| B2 | without | 12.841 | 13.219 | 11.871 | 20.188 | 21,101 | 1 | 0 |
| B2 | with | 1.811 | 1.952 | 1.496 | 3.053 | 0 | 1 | 1,066 |
| B3 | without | 9.706 | 10.139 | 8.656 | 15.274 | 21,101 | 1 | 0 |
| B3 | with | 0.545 | 0.574 | 0.493 | 0.795 | 0 | 1 | 0 |
| B4 | without | 7.999 | 8.153 | 5.434 | 13.548 | 21,101 | 1 | 0 |
| B4 | with | 0.997 | 1.017 | 0.774 | 1.488 | 0 | 1 | 1,054 |
| B5 | without | 23.552 | 25.030 | 17.187 | 39.849 | 21,606 | 1 | 0 |
| B5 | with | 6.022 | 6.027 | 5.239 | 7.004 | 0 | 1 | 2,522 |
| B6 | without | 43.236 | 43.451 | 37.174 | 55.248 | 21,108 | 23,328 | 0 |
| B6 | with | 34.663 | 35.197 | 29.617 | 41.867 | 7 | 21,882 | 11,706 |
| B7 | without | 0.911 | 0.942 | 0.801 | 1.185 | 801 | 1 | 0 |
| B7 | with | 0.661 | 0.657 | 0.483 | 0.874 | 0 | 1 | 27 |
| BX1 | without | 102.356 | 104.838 | 91.928 | 125.957 | 21,114 | 63,109 | 0 |
| BX1 | with | 110.901 | 116.261 | 89.201 | 171.004 | 21,114 | 63,109 | 0 |
| B8a | with | 7.715 | 7.788 | 7.073 | 8.550 | 0 | 1 | 21,100 |
| B8b | with | 0.701 | 0.718 | 0.590 | 0.909 | 0 | 1 | 1,066 |
| B9a | with | 41.158 | 41.080 | 36.522 | 50.150 | 0 | 801 | 21,900 |
| B9b | with | 39.283 | 40.510 | 36.584 | 51.252 | 0 | 801 | 21,900 |

### 4.3 EXPLAIN plans

| Query | Config | Access type | Key used | Rows examined | Extra |
|---|---|---|---|---:|---|
| B1 | without | `ref` | `uq_products_config` | 32 | Using where; Using filesort |
| B1 | with | `ref` | `uq_products_config` | 32 | Using where; Using filesort |
| B2 | without | `ALL` | — | 20,741 | Using where |
| B2 | with | `range` | `idx_sales_covering` | 1,066 | Using where; Using index |
| B3 | without | `ALL` | — | 20,741 | Using filesort |
| B3 | with | `index` | `idx_sales_covering` | 10 | Backward index scan; Using index |
| B4 | without | `ALL` | — | 20,286 | Using where |
| B4 | with | `ref` | `idx_shipments_status` | 1,054 | Using where; Using index |
| B5 | without | `ALL` | — | 21,509 | Using where |
| B5 | with | `range` | `idx_payments_date` | 2,522 | Using index condition; Using where |
| B6 | without | `ALL` | — | 20,741 | Using where; Using temporary |
| B6 | with | `range` | `idx_sales_covering` | 10,370 | Using where; Using index; Using temporary |
| B7 | without | `ALL` | — | 800 | Using where |
| B7 | with | `range` | `idx_customers_name` | 27 | Using where; Using index |
| BX1 | without | `ALL` | — | 20,741 | Using where; Using temporary |
| BX1 | with | `ALL` | — | 20,741 | Using where; Using temporary |
| B8a | with | `index` | `idx_sales_date` | 20,741 | Using where; Using index |
| B8b | with | `range` | `idx_sales_date` | 1,066 | Using where; Using index |
| B9a | with | `index` | `idx_customers_city` | 800 | Using index |
| B9b | with | `index` | `PRIMARY` | 800 | Using index |

## 5. Analysis

### 5.1 Queries that benefit from the indexes

- **B2 (monthly aggregate): 12.84 ms → 1.81 ms (7.1×).** Without an index the
  server reads all 21,100 sales rows (`Handler_read_rnd_next = 21,101`). With
  `idx_sales_covering (sale_date, product_id, quantity, selling_price)` the query
  becomes a `range` scan over 1,066 index entries and is answered from the index
  alone (`Using index`, no table look-ups), so the number of rows touched drops by
  a factor of 20.
- **B3 (latest 10 sales): 9.71 ms → 0.55 ms (17.8×).** The non-indexed plan reads
  the whole table and sorts it (`Using filesort`). With the index the optimizer
  performs a backward index scan and stops after 10 entries; the sort disappears.
  This is the largest relative gain in the benchmark.
- **B4 (shipments by status): 8.00 ms → 1.00 ms (8.0×)** and **B7 (customer prefix
  search): 0.91 ms → 0.66 ms (1.4×).** Both replace a full table scan by a `ref` /
  `range` access on a low-cardinality and a high-cardinality column respectively.
  B7 is fast even without an index because the table has only 800 rows; the
  absolute gain (0.25 ms) is small but the number of examined rows falls from 800
  to 27.
- **B5 (payments in a window, status filter): 23.55 ms → 6.02 ms (3.9×).** The
  range scan on `idx_payments_date` reads 2,522 entries; the residual
  `payment_status = 'Paid'` predicate is evaluated on the table rows
  (`Using index condition`). A composite index on
  `(payment_status, payment_date)` would allow a second range narrowing; this is
  discussed in section 5.3.

### 5.2 Queries that do not benefit — and why

- **B1 (product brand + price): 0.71 ms vs. 0.87 ms.** The two timings are within
  noise (min 0.63 ms in both configurations) and the plan is identical in both
  configurations: the optimizer uses the `brand` prefix of the composite unique
  key `uq_products_config (brand, model, cpu, ram_gb, storage_gb, condition_type)`
  with 32 rows examined. The dedicated index `idx_products_brand` is therefore
  **redundant for equality predicates on `brand`** — an example of an index that
  costs space and write time without being selected by the optimizer. The
  remaining cost of B1 is the `ORDER BY selling_price` (filesort over 32 rows),
  not the access path. A composite index `(brand, selling_price)` would remove the
  sort; whether that is worth it depends on how often the query runs.
- **BX1 (three-table join, revenue by city): 102 ms vs. 111 ms.** The predicate
  `sale_date >= '2025-01-01'` matches every row, so the optimizer correctly
  prefers a full scan of `sales` (20,741 rows) together with hash joins into
  `customers` (800 rows) and `products` (150 rows); no index can reduce the number
  of rows that must be aggregated. The cost is dominated by
  `Handler_read_key = 63,109` look-ups (one per sales row for each dimension
  table) and by the temporary table needed for `GROUP BY c.city`. The measurement
  also shows the difference between a selective index range scan (B2) and a
  non-selective predicate: an index is useful only when it is **selective**.
- **B6 (join revenue by brand, 2026): 43.24 ms → 34.66 ms (1.2×).** The index
  reduces the sales rows from 20,741 to 10,370 with an index-only range scan, but
  the query still needs 21,882 primary-key look-ups (one per sales row for the
  product table plus the temporary table used for grouping), so the join and the
  aggregation dominate. A denormalised `brand` column in `sales` (or a materialised
  summary table) would remove the join; a covering index
  `idx_sales_covering` already avoids the table look-ups on `sales`.

### 5.3 Query optimisation

- **B8 — sargable predicates:** the predicate `DATE_FORMAT(sale_date, '%Y-%m') =
  '2026-06'` applies a function to the indexed column, so MySQL can only scan
  every index entry (`type = index`, 20,741 entries, 7.72 ms). Rewriting it as
  `sale_date >= '2026-06-01' AND sale_date < '2026-07-01'` produces a `range` scan
  of 1,066 entries and runs in 0.70 ms — **11.0× faster** with exactly the same
  result. This is the most important practical lesson of the benchmark: the
  predicate, not only the index, decides whether the index can be used.
- **B9 — correlated subquery vs. join:** `B9a` (one correlated scalar subquery per
  customer) and `B9b` (LEFT JOIN + GROUP BY) have the same plan and almost the
  same cost (41.16 ms vs. 39.28 ms, both 801 key look-ups and 21,900 index
  entries). MySQL 8.0's optimizer decorrelates the subquery and turns it into a
  join with grouping, so the hand-written rewrite does not help for this simple
  case. Two lessons follow: (a) always verify a rewrite with `EXPLAIN` instead of
  assuming an improvement, and (b) the remaining cost (≈ 40 ms) is the grouping
  over 21,900 rows, not the subquery.
- **Possible further optimisations (not applied):** a composite index
  `payments (payment_status, payment_date)` for B5; a composite index
  `products (brand, selling_price)` or an index on `selling_price` to avoid the
  filesort in B1; a summary table or a generated column `sale_month` for the
  monthly report; partitioning `sales` by year for very large volumes.

## 6. Limitations of the measurement

- **Small dataset.** 44,272 rows and ≈ 13 MB of data fit into the 128 MB buffer
  pool, so every measurement is a warm-cache measurement: disk I/O, which dominates
  real workloads, does not appear. The timings show the CPU cost of row access
  and aggregation, and the handler counters show how many rows were touched — the
  latter is the reliable indicator at this scale.
- **Absolute times of a few tenths of a millisecond** are close to the resolution
  of the client-side timer and are affected by Python and socket overhead; the
  differences of B1 (0.71 vs. 0.87 ms) and B7 (0.91 vs. 0.66 ms) are within or
  close to noise, which is why section 5.2 treats B1 as "no difference".
- **Single session, no concurrency.** The benchmark runs one query at a time; it
  does not measure lock contention, write amplification or the effect of the
  secondary indexes on `INSERT`/`UPDATE` performance.
- **The `without_indexes` configuration is not a production state.** InnoDB keeps
  the indexes of the foreign keys, so a completely unindexed schema cannot be
  measured. The comparison therefore shows the effect of the *additional*
  secondary indexes only.
- **Rounded optimizer estimates.** `EXPLAIN` `rows` is an estimate from the
  statistics collected by `ANALYZE TABLE`; the handler counters were used to
  confirm the real number of rows touched.

## 7. Conclusion of the analysis

Indexing reduced the execution time of the selective reporting queries by 3.9× to
17.8× and, more importantly, reduced the number of rows examined from 21,000 to
between 1,000 and 2,500. The benchmark also shows the limits of indexing: indexes
do not help non-selective predicates (BX1), they can be redundant when a composite
unique key already covers the predicate (B1), and a rewrite of the predicate
(B8) or of the query structure (B9) can be as important as the index itself. For
this schema, the most useful indexes are the covering index on `sales` and the
date/status indexes on `payments` and `shipments`; at the current data volume the
difference is small in absolute terms, and it would grow with the table sizes.
