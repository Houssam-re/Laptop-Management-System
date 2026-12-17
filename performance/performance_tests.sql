-- ============================================================================
-- Laptop Inventory and Sales Management System
-- File    : performance/performance_tests.sql
-- Purpose : Benchmark queries, EXPLAIN plans and index on/off procedure used
--           for the performance analysis of the course report.
--
-- Method
--   1. Load the database from database/schema.sql, sample_data.sql and
--      database/indexes.sql (state "with_indexes").
--   2. Run every query once to warm the InnoDB buffer pool, then N times and
--      record the median execution time (see performance/run_benchmark.py,
--      which performs the whole procedure automatically and stores the raw
--      values in performance/results.csv).
--   3. Repeat the same measurements after removing the secondary indexes
--      (state "without_indexes").  The statements that remove the indexes are
--      listed in section 4 below; they are executed by run_benchmark.py and by
--      this script in the order shown.
--   4. Record the EXPLAIN plan (access type, key, estimated rows, Extra) and
--      the InnoDB handler counters (Handler_read_key / Handler_read_next /
--      Handler_read_rnd_next) for each query.
--
-- Notes
--   * The dataset is small (about 44 000 rows in total, 25 MB including
--     indexes) and fits completely into the 128 MB buffer pool, therefore
--     every measurement is a warm-cache measurement.
--   * Timing was measured with time.perf_counter() around the round trip of
--     the PyMySQL client (20 iterations per query, median reported).
-- ============================================================================

USE laptop_management;

-- ============================================================================
-- 1. Environment
-- ============================================================================
SELECT VERSION() AS mysql_version,
       @@version_comment AS build,
       @@innodb_buffer_pool_size / 1024 / 1024 AS buffer_pool_mb,
       @@innodb_page_size AS page_size;

SELECT table_name,
       table_rows AS estimated_rows,
       ROUND(data_length / 1024 / 1024, 2) AS data_mb,
       ROUND(index_length / 1024 / 1024, 2) AS index_mb
FROM information_schema.tables
WHERE table_schema = 'laptop_management'
ORDER BY table_name;

-- ============================================================================
-- 2. Benchmark queries (run in both configurations)
-- ============================================================================

-- B1. Product lookup by brand and price range --------------------------------
SELECT product_id, model, selling_price
FROM products
WHERE brand = 'Lenovo' AND selling_price < 800
ORDER BY selling_price;

EXPLAIN SELECT product_id, model, selling_price
FROM products
WHERE brand = 'Lenovo' AND selling_price < 800
ORDER BY selling_price;

-- B2. One month of sales aggregated ------------------------------------------
SELECT COUNT(*) AS orders, SUM(quantity) AS units,
       SUM(quantity * selling_price) AS revenue
FROM sales
WHERE sale_date BETWEEN '2026-06-01' AND '2026-06-30';

EXPLAIN SELECT COUNT(*) AS orders, SUM(quantity) AS units,
       SUM(quantity * selling_price) AS revenue
FROM sales
WHERE sale_date BETWEEN '2026-06-01' AND '2026-06-30';

-- B3. Ten most recent sales (ORDER BY ... LIMIT) ------------------------------
SELECT sale_id, sale_date, product_id, quantity, selling_price
FROM sales
ORDER BY sale_date DESC
LIMIT 10;

EXPLAIN SELECT sale_id, sale_date, product_id, quantity, selling_price
FROM sales
ORDER BY sale_date DESC
LIMIT 10;

-- B4. Shipment count by delivery status --------------------------------------
SELECT COUNT(*) FROM shipments WHERE delivery_status = 'In Transit';

EXPLAIN SELECT COUNT(*) FROM shipments WHERE delivery_status = 'In Transit';

-- B5. Paid payments in a two-month window ------------------------------------
SELECT COUNT(*) AS payments, SUM(amount) AS total
FROM payments
WHERE payment_date BETWEEN '2026-10-01' AND '2026-11-30'
  AND payment_status = 'Paid';

EXPLAIN SELECT COUNT(*) AS payments, SUM(amount) AS total
FROM payments
WHERE payment_date BETWEEN '2026-10-01' AND '2026-11-30'
  AND payment_status = 'Paid';

-- B6. JOIN: revenue by brand for 2026 (sales x products) ---------------------
SELECT p.brand, COUNT(*) AS orders, SUM(s.quantity * s.selling_price) AS revenue
FROM sales AS s
JOIN products AS p ON p.product_id = s.product_id
WHERE s.sale_date >= '2026-01-01'
GROUP BY p.brand;

EXPLAIN SELECT p.brand, COUNT(*) AS orders, SUM(s.quantity * s.selling_price) AS revenue
FROM sales AS s
JOIN products AS p ON p.product_id = s.product_id
WHERE s.sale_date >= '2026-01-01'
GROUP BY p.brand;

-- B7. Customer prefix search -------------------------------------------------
SELECT customer_id, customer_name
FROM customers
WHERE customer_name LIKE 'Wang%';

EXPLAIN SELECT customer_id, customer_name
FROM customers
WHERE customer_name LIKE 'Wang%';

-- BX1. JOIN: revenue by customer city (sales x customers x products) --------
SELECT c.city, COUNT(*) AS orders, SUM(s.quantity * s.selling_price) AS revenue
FROM sales AS s
JOIN customers AS c ON c.customer_id = s.customer_id
JOIN products  AS p ON p.product_id  = s.product_id
WHERE s.sale_date >= '2025-01-01'
GROUP BY c.city;

EXPLAIN SELECT c.city, COUNT(*) AS orders, SUM(s.quantity * s.selling_price) AS revenue
FROM sales AS s
JOIN customers AS c ON c.customer_id = s.customer_id
JOIN products  AS p ON p.product_id  = s.product_id
WHERE s.sale_date >= '2025-01-01'
GROUP BY c.city;

-- ============================================================================
-- 3. Query optimisation pairs (indexed configuration)
-- ============================================================================

-- B8a. Non-sargable predicate: a function is applied to the indexed column,
--      so the index cannot be used for a range scan ------------------------
SELECT COUNT(*) FROM sales WHERE DATE_FORMAT(sale_date, '%Y-%m') = '2026-06';

EXPLAIN SELECT COUNT(*) FROM sales WHERE DATE_FORMAT(sale_date, '%Y-%m') = '2026-06';

-- B8b. Equivalent sargable predicate: the range is expressed with constants -
SELECT COUNT(*) FROM sales
WHERE sale_date >= '2026-06-01' AND sale_date < '2026-07-01';

EXPLAIN SELECT COUNT(*) FROM sales
WHERE sale_date >= '2026-06-01' AND sale_date < '2026-07-01';

-- B9a. Revenue per customer with a correlated scalar subquery ----------------
SELECT c.customer_id,
       (SELECT SUM(s.quantity * s.selling_price) FROM sales AS s
        WHERE s.customer_id = c.customer_id) AS revenue
FROM customers AS c;

-- B9b. Equivalent rewrite with LEFT JOIN + GROUP BY ---------------------------
SELECT c.customer_id, SUM(s.quantity * s.selling_price) AS revenue
FROM customers AS c
LEFT JOIN sales AS s ON s.customer_id = c.customer_id
GROUP BY c.customer_id;

-- ============================================================================
-- 4. Removing / recreating the secondary indexes
--    (run_benchmark.py automates this; the statements are kept here so that
--     the measurement can be reproduced with the mysql client alone.)
-- ============================================================================
-- Baseline (without_indexes):
--   DROP INDEX idx_products_brand          ON products;
--   DROP INDEX idx_products_price          ON products;
--   DROP INDEX idx_products_warranty_end   ON products;
--   DROP INDEX idx_inventory_available     ON inventory;
--   DROP INDEX idx_purchases_date          ON purchases;
--   DROP INDEX idx_purchases_supplier_date ON purchases;
--   DROP INDEX idx_customers_name          ON customers;
--   DROP INDEX idx_customers_city          ON customers;
--   DROP INDEX idx_sales_date              ON sales;
--   DROP INDEX idx_sales_product_date      ON sales;
--   DROP INDEX idx_sales_covering          ON sales;
--   DROP INDEX idx_payments_date           ON payments;
--   DROP INDEX idx_payments_status_date    ON payments;
--   DROP INDEX idx_shipments_status        ON shipments;
--   ANALYZE TABLE products, inventory, purchases, sales, customers, payments, shipments;
--
-- Indexed again:
--   mysql -u <user> -p laptop_management < database/indexes.sql
--   ANALYZE TABLE products, inventory, purchases, sales, customers, payments, shipments;
