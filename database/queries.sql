-- ============================================================================
-- Laptop Inventory and Sales Management System
-- File    : database/queries.sql
-- Purpose : Demonstration of the SQL functionality of the project.
--           The script is read-only with respect to the sample data: the
--           INSERT / UPDATE / DELETE examples work on a dedicated demo record
--           that is removed again at the end of the section.
-- Prereq. : mysql -u <user> -p < database/schema.sql
--           mysql -u <user> -p laptop_management < database/sample_data.sql
--           mysql -u <user> -p laptop_management < database/indexes.sql
-- Run with: mysql -u <user> -p --table < database/queries.sql
-- ============================================================================

USE laptop_management;

-- ============================================================================
-- PART 1 - CREATE DATABASE / CREATE TABLE
--   The full DDL is in database/schema.sql (8 base tables, constraints, views).
--   Here a TEMPORARY table is created to summarise sales per brand, which
--   demonstrates CREATE TABLE ... and INSERT ... SELECT without changing the
--   permanent schema.
-- ============================================================================
CREATE DATABASE IF NOT EXISTS laptop_management
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

DROP TEMPORARY TABLE IF EXISTS tmp_brand_summary;

CREATE TEMPORARY TABLE tmp_brand_summary (
    brand         VARCHAR(40)    NOT NULL,
    models_sold   INT            NOT NULL,
    units_sold    INT            NOT NULL,
    revenue       DECIMAL(14, 2) NOT NULL,
    PRIMARY KEY (brand)
) ENGINE = InnoDB;

INSERT INTO tmp_brand_summary (brand, models_sold, units_sold, revenue)
SELECT p.brand,
       COUNT(DISTINCT s.product_id),
       SUM(s.quantity),
       SUM(s.quantity * s.selling_price)
FROM sales AS s
JOIN products AS p ON p.product_id = s.product_id
GROUP BY p.brand;

SELECT * FROM tmp_brand_summary ORDER BY revenue DESC;

-- Structure of the base tables (primary keys, foreign keys, checks)
SHOW CREATE TABLE products;
SHOW CREATE TABLE payments;

-- ============================================================================
-- PART 2 - INSERT / UPDATE / DELETE
--   A complete demo transaction for a new customer, sale, payment and
--   shipment.  The records are deleted again at the end of the section.
-- ============================================================================
START TRANSACTION;

INSERT INTO customers (customer_name, phone, email, address, city, customer_type)
VALUES ('Demo Customer', '+86-13800000000', 'demo.customer@example.com',
        'No. 1 Demo Road, Xuanwu District, Nanjing, Jiangsu', 'Nanjing', 'Individual');

SET @demo_customer_id = LAST_INSERT_ID();

INSERT INTO sales (customer_id, product_id, quantity, selling_price, sale_date)
SELECT @demo_customer_id, p.product_id, 1, p.selling_price, CURRENT_DATE()
FROM products AS p
WHERE p.brand = 'Lenovo' AND p.model = 'ThinkPad E14 Gen 5' AND p.condition_type = 'New'
LIMIT 1;

SET @demo_sale_id = LAST_INSERT_ID();

INSERT INTO payments (sale_id, amount, payment_date, payment_method, payment_status)
SELECT @demo_sale_id, quantity * selling_price, CURRENT_DATE(), 'Online Payment', 'Pending'
FROM sales WHERE sale_id = @demo_sale_id;

INSERT INTO shipments (sale_id, shipping_company, tracking_number, shipping_date, delivery_status)
VALUES (@demo_sale_id, 'SF Express', 'SF-DEMO-00000001', CURRENT_DATE(), 'Preparing');

-- the inserted rows
SELECT s.sale_id, c.customer_name, p.brand, p.model, s.quantity, s.selling_price
FROM sales AS s
JOIN customers AS c ON c.customer_id = s.customer_id
JOIN products  AS p ON p.product_id  = s.product_id
WHERE s.sale_id = @demo_sale_id;

-- UPDATE: the customer changes the order from 1 to 2 units and gets a discount
UPDATE sales
SET quantity = 2, selling_price = ROUND(selling_price * 0.95, 2)
WHERE sale_id = @demo_sale_id;

UPDATE payments
SET amount = (SELECT quantity * selling_price FROM sales WHERE sale_id = @demo_sale_id)
WHERE sale_id = @demo_sale_id;

-- the updated rows
SELECT sale_id, quantity, selling_price, quantity * selling_price AS total_amount
FROM sales WHERE sale_id = @demo_sale_id;

SELECT payment_id, amount, payment_status FROM payments WHERE sale_id = @demo_sale_id;

-- DELETE: remove the demo records (children first, then the parent)
DELETE FROM shipments WHERE sale_id = @demo_sale_id;
DELETE FROM payments  WHERE sale_id = @demo_sale_id;
DELETE FROM sales     WHERE sale_id = @demo_sale_id;
DELETE FROM customers WHERE customer_id = @demo_customer_id;

COMMIT;

-- verification: the demo records no longer exist
SELECT COUNT(*) AS remaining_demo_rows
FROM sales WHERE sale_id = @demo_sale_id;

-- ============================================================================
-- PART 3 - SELECT / WHERE / ORDER BY / LIMIT
-- ============================================================================

-- 3.1 All laptops that are currently available
SELECT p.product_id, p.brand, p.model, p.condition_type,
       p.ram_gb, p.storage_gb, p.selling_price, i.available_quantity
FROM products AS p
JOIN inventory AS i ON i.product_id = p.product_id
WHERE i.available_quantity > 0
ORDER BY p.brand, p.model
LIMIT 15;

-- 3.2 Gaming laptops with an NVIDIA GPU, ordered by price
SELECT brand, model, cpu, gpu, ram_gb, storage_gb, selling_price
FROM products
WHERE gpu LIKE 'NVIDIA%' AND selling_price BETWEEN 800 AND 1500
ORDER BY selling_price DESC
LIMIT 15;

-- 3.3 Products whose model name contains "ThinkPad" or "ROG"
SELECT product_id, brand, model, cpu, selling_price
FROM products
WHERE model LIKE '%ThinkPad%' OR model LIKE 'ROG%'
ORDER BY brand, selling_price DESC;

-- 3.4 The ten most expensive products currently in stock
SELECT p.brand, p.model, p.selling_price, i.available_quantity
FROM products AS p
JOIN inventory AS i ON i.product_id = p.product_id
WHERE i.available_quantity > 0
ORDER BY p.selling_price DESC
LIMIT 10;

-- ============================================================================
-- PART 4 - AGGREGATE FUNCTIONS / GROUP BY / HAVING
-- ============================================================================

-- 4.1 Catalogue statistics per brand
SELECT brand,
       COUNT(*)                        AS product_count,
       MIN(selling_price)              AS min_price,
       MAX(selling_price)              AS max_price,
       ROUND(AVG(selling_price), 2)    AS avg_price,
       ROUND(AVG(purchase_price), 2)   AS avg_cost,
       ROUND(AVG(selling_price - purchase_price), 2) AS avg_unit_margin
FROM products
GROUP BY brand
ORDER BY product_count DESC;

-- 4.2 Units sold and revenue per brand, only brands with more than 2 000 units
SELECT p.brand,
       SUM(s.quantity)                        AS units_sold,
       COUNT(DISTINCT s.product_id)           AS models_sold,
       ROUND(SUM(s.quantity * s.selling_price), 2) AS revenue
FROM sales AS s
JOIN products AS p ON p.product_id = s.product_id
GROUP BY p.brand
HAVING SUM(s.quantity) > 2000
ORDER BY revenue DESC;

-- 4.3 Best-selling products (units sold)
SELECT p.product_id, p.brand, p.model, p.condition_type,
       SUM(s.quantity)                             AS units_sold,
       ROUND(SUM(s.quantity * s.selling_price), 2) AS revenue
FROM sales AS s
JOIN products AS p ON p.product_id = s.product_id
GROUP BY p.product_id, p.brand, p.model, p.condition_type
ORDER BY units_sold DESC, revenue DESC
LIMIT 10;

-- 4.4 Monthly sales summary (number of sales, units, revenue)
SELECT DATE_FORMAT(s.sale_date, '%Y-%m') AS sales_month,
       COUNT(*)                          AS orders,
       SUM(s.quantity)                   AS units,
       ROUND(SUM(s.quantity * s.selling_price), 2) AS revenue
FROM sales AS s
GROUP BY DATE_FORMAT(s.sale_date, '%Y-%m')
ORDER BY sales_month;

-- 4.5 Average selling price per condition type
SELECT condition_type, COUNT(*) AS products,
       ROUND(AVG(purchase_price), 2) AS avg_cost,
       ROUND(AVG(selling_price), 2)  AS avg_price
FROM products
GROUP BY condition_type;

-- ============================================================================
-- PART 5 - INNER JOIN / LEFT JOIN
-- ============================================================================

-- 5.1 Sales with customer and product information (INNER JOIN of three tables)
SELECT s.sale_id, s.sale_date, c.customer_name, c.city,
       p.brand, p.model, s.quantity, s.selling_price,
       ROUND(s.quantity * s.selling_price, 2) AS total_amount
FROM sales AS s
JOIN customers AS c ON c.customer_id = s.customer_id
JOIN products  AS p ON p.product_id  = s.product_id
ORDER BY s.sale_date DESC, s.sale_id DESC
LIMIT 15;

-- 5.2 Customers who have never bought anything (LEFT JOIN ... IS NULL)
SELECT c.customer_id, c.customer_name, c.city, c.customer_type
FROM customers AS c
LEFT JOIN sales AS s ON s.customer_id = c.customer_id
WHERE s.sale_id IS NULL
ORDER BY c.customer_id;

-- 5.3 Products that have never been sold (LEFT JOIN ... IS NULL)
SELECT p.product_id, p.brand, p.model, p.condition_type, i.available_quantity
FROM products AS p
JOIN inventory AS i ON i.product_id = p.product_id
LEFT JOIN sales AS s ON s.product_id = p.product_id
WHERE s.sale_id IS NULL
ORDER BY p.brand, p.model;

-- 5.4 Sales together with their payment and shipment status
SELECT s.sale_id, s.sale_date, p.brand, p.model,
       pay.payment_status, pay.payment_method,
       sh.delivery_status, sh.shipping_company, sh.tracking_number
FROM sales AS s
JOIN products  AS p   ON p.product_id   = s.product_id
LEFT JOIN payments AS pay ON pay.sale_id = s.sale_id
LEFT JOIN shipments AS sh ON sh.sale_id  = s.sale_id
ORDER BY s.sale_date DESC
LIMIT 15;

-- 5.5 Supplier purchase history with product information
SELECT sup.supplier_name, pu.purchase_date, p.brand, p.model,
       pu.quantity, pu.purchase_price,
       ROUND(pu.quantity * pu.purchase_price, 2) AS purchase_total
FROM purchases AS pu
JOIN suppliers AS sup ON sup.supplier_id = pu.supplier_id
JOIN products  AS p   ON p.product_id    = pu.product_id
WHERE sup.supplier_id = 9
ORDER BY pu.purchase_date DESC
LIMIT 15;

-- 5.6 Total purchases and sales per supplier (aggregate over a join)
SELECT sup.supplier_id, sup.supplier_name, sup.city,
       COUNT(pu.purchase_id)                      AS purchase_lots,
       SUM(pu.quantity)                           AS units_purchased,
       ROUND(SUM(pu.quantity * pu.purchase_price), 2) AS total_cost
FROM suppliers AS sup
LEFT JOIN purchases AS pu ON pu.supplier_id = sup.supplier_id
GROUP BY sup.supplier_id, sup.supplier_name, sup.city
ORDER BY total_cost DESC;

-- ============================================================================
-- PART 6 - SUBQUERIES
-- ============================================================================

-- 6.1 Products priced above the catalogue average
SELECT product_id, brand, model, selling_price
FROM products
WHERE selling_price > (SELECT AVG(selling_price) FROM products)
ORDER BY selling_price DESC
LIMIT 10;

-- 6.2 Customers without any sale (NOT EXISTS)
SELECT c.customer_id, c.customer_name, c.city
FROM customers AS c
WHERE NOT EXISTS (SELECT 1 FROM sales AS s WHERE s.customer_id = c.customer_id)
ORDER BY c.customer_id;

-- 6.3 The most recent sale of every product (correlated subquery)
SELECT s.product_id, p.brand, p.model, s.sale_id, s.sale_date, s.quantity, s.selling_price
FROM sales AS s
JOIN products AS p ON p.product_id = s.product_id
WHERE s.sale_date = (SELECT MAX(s2.sale_date) FROM sales AS s2 WHERE s2.product_id = s.product_id)
ORDER BY s.product_id
LIMIT 15;

-- 6.4 Products whose stock is below the average stock level
SELECT p.product_id, p.brand, p.model, i.available_quantity
FROM products AS p
JOIN inventory AS i ON i.product_id = p.product_id
WHERE i.available_quantity < (SELECT AVG(available_quantity) FROM inventory)
ORDER BY i.available_quantity;

-- 6.5 Brands whose revenue is above the average revenue per brand
SELECT brand, revenue
FROM (
    SELECT p.brand, SUM(s.quantity * s.selling_price) AS revenue
    FROM sales AS s
    JOIN products AS p ON p.product_id = s.product_id
    GROUP BY p.brand
) AS brand_revenue
WHERE revenue > (SELECT AVG(revenue) FROM (
    SELECT SUM(s.quantity * s.selling_price) AS revenue
    FROM sales AS s
    JOIN products AS p ON p.product_id = s.product_id
    GROUP BY p.brand
) AS avg_revenue)
ORDER BY revenue DESC;

-- ============================================================================
-- PART 7 - THE TEN REQUIRED BUSINESS QUERIES
-- ============================================================================

-- Q1. Display all available laptops (with stock and margin)
SELECT p.product_id, p.brand, p.model, p.cpu, p.gpu, p.ram_gb, p.storage_gb,
       p.condition_type, p.selling_price, i.available_quantity,
       ROUND(p.selling_price - p.purchase_price, 2) AS unit_margin
FROM products AS p
JOIN inventory AS i ON i.product_id = p.product_id
WHERE i.available_quantity > 0
ORDER BY p.brand, p.model;

-- Q2. Find laptops below the minimum stock level
SELECT product_id, brand, model, condition_type,
       available_quantity, min_stock_threshold, shortage_quantity, alert_level
FROM v_low_stock
ORDER BY shortage_quantity DESC, brand, model;

-- Q3. Display sales for a specific customer (customer_id = 1)
SELECT s.sale_id, s.sale_date, p.brand, p.model, s.quantity, s.selling_price,
       ROUND(s.quantity * s.selling_price, 2) AS total_amount
FROM sales AS s
JOIN products AS p ON p.product_id = s.product_id
WHERE s.customer_id = 1
ORDER BY s.sale_date DESC;

-- Q4. Calculate total revenue
SELECT COUNT(*)                                    AS sales_orders,
       SUM(quantity)                               AS units_sold,
       ROUND(SUM(quantity * selling_price), 2)     AS total_revenue
FROM sales;

-- Q5. Calculate total profit (revenue - cost of goods sold)
SELECT ROUND(SUM(revenue), 2)       AS total_revenue,
       ROUND(SUM(cost_of_goods), 2) AS total_cost_of_goods,
       ROUND(SUM(gross_profit), 2)  AS gross_profit,
       ROUND(SUM(gross_profit) / SUM(revenue) * 100, 2) AS gross_margin_percent
FROM v_sales_profit;

-- Q6. Identify the best-selling laptop brand (by units and by revenue)
SELECT p.brand,
       SUM(s.quantity)                              AS units_sold,
       ROUND(SUM(s.quantity * s.selling_price), 2)  AS revenue
FROM sales AS s
JOIN products AS p ON p.product_id = s.product_id
GROUP BY p.brand
ORDER BY units_sold DESC;

-- Q7. Display monthly sales
SELECT DATE_FORMAT(s.sale_date, '%Y-%m') AS sales_month,
       COUNT(*)                          AS orders,
       SUM(s.quantity)                   AS units_sold,
       ROUND(SUM(s.quantity * s.selling_price), 2) AS revenue,
       ROUND(SUM(s.quantity * (s.selling_price - p.purchase_price)), 2) AS gross_profit
FROM sales AS s
JOIN products AS p ON p.product_id = s.product_id
GROUP BY DATE_FORMAT(s.sale_date, '%Y-%m')
ORDER BY sales_month;

-- Q8. Identify expired warranties (and those expiring within 30 days)
SELECT product_id, brand, model, warranty_start, warranty_end, days_remaining, warranty_status
FROM v_warranty_status
WHERE warranty_status IN ('Expired', 'Expiring Soon')
ORDER BY warranty_end;

-- Q9. Display purchase history for a supplier (supplier_id = 9)
SELECT pu.purchase_id, pu.purchase_date, p.brand, p.model,
       pu.quantity, pu.purchase_price,
       ROUND(pu.quantity * pu.purchase_price, 2) AS line_total
FROM purchases AS pu
JOIN products AS p ON p.product_id = pu.product_id
WHERE pu.supplier_id = 9
ORDER BY pu.purchase_date;

-- Q10. Track shipment statuses
SELECT delivery_status,
       COUNT(*)                                     AS shipments,
       ROUND(COUNT(*) / (SELECT COUNT(*) FROM shipments) * 100, 1) AS percentage
FROM shipments
GROUP BY delivery_status
ORDER BY shipments DESC;

-- Q10b. Shipments that are still on the way
SELECT sh.shipment_id, sh.tracking_number, sh.shipping_company, sh.shipping_date,
       s.sale_id, s.sale_date, c.customer_name, c.city
FROM shipments AS sh
JOIN sales     AS s ON s.sale_id     = sh.sale_id
JOIN customers AS c ON c.customer_id = s.customer_id
WHERE sh.delivery_status IN ('Preparing', 'In Transit')
ORDER BY sh.shipping_date DESC
LIMIT 20;

-- ============================================================================
-- PART 8 - THE THREE REQUIRED FEATURES
-- ============================================================================

-- 8.1 Low-stock alert: products below their reorder threshold
SELECT * FROM v_low_stock ORDER BY shortage_quantity DESC;

-- 8.1b Low-stock alert expressed directly with a query (without the view)
SELECT p.product_id, p.brand, p.model,
       i.available_quantity, i.min_stock_threshold,
       (i.min_stock_threshold - i.available_quantity) AS shortage_quantity
FROM products AS p
JOIN inventory AS i ON i.product_id = p.product_id
WHERE i.available_quantity < i.min_stock_threshold
ORDER BY shortage_quantity DESC;

-- 8.2 Warranty tracking: expired vs. active warranties
SELECT warranty_status, COUNT(*) AS products
FROM v_warranty_status
GROUP BY warranty_status;

-- 8.2b Active warranties, soonest expiry first
SELECT product_id, brand, model, warranty_start, warranty_end, days_remaining
FROM v_warranty_status
WHERE warranty_status = 'Active'
ORDER BY warranty_end
LIMIT 15;

-- 8.3 Sales and profit analysis: totals, best-selling brands, monthly summary
SELECT ROUND(SUM(revenue), 2) AS total_revenue,
       ROUND(SUM(cost_of_goods), 2) AS total_cost,
       ROUND(SUM(gross_profit), 2) AS gross_profit
FROM v_sales_profit;

-- 8.3b Revenue and gross profit per brand
SELECT brand,
       ROUND(SUM(revenue), 2)     AS revenue,
       ROUND(SUM(gross_profit), 2) AS gross_profit,
       ROUND(SUM(gross_profit) / SUM(revenue) * 100, 2) AS margin_percent
FROM v_sales_profit
GROUP BY brand
ORDER BY gross_profit DESC;

-- 8.3c Best-selling products by units and gross profit
SELECT product_id, brand, model, condition_type,
       SUM(quantity)               AS units_sold,
       ROUND(SUM(revenue), 2)      AS revenue,
       ROUND(SUM(gross_profit), 2) AS gross_profit
FROM v_sales_profit
GROUP BY product_id, brand, model, condition_type
ORDER BY units_sold DESC
LIMIT 10;

-- 8.3d Monthly profit summary
SELECT DATE_FORMAT(sale_date, '%Y-%m') AS sales_month,
       ROUND(SUM(revenue), 2)       AS revenue,
       ROUND(SUM(cost_of_goods), 2) AS cost_of_goods,
       ROUND(SUM(gross_profit), 2)  AS gross_profit
FROM v_sales_profit
GROUP BY DATE_FORMAT(sale_date, '%Y-%m')
ORDER BY sales_month;

-- ============================================================================
-- PART 9 - INDEX CREATION AND VERIFICATION
--   database/indexes.sql creates the production indexes.  Here a temporary
--   index is created, checked with EXPLAIN and dropped again.
-- ============================================================================
CREATE INDEX idx_customers_phone ON customers (phone);

SHOW INDEX FROM customers WHERE Key_name = 'idx_customers_phone';

EXPLAIN SELECT customer_id, customer_name FROM customers WHERE phone = '+86-13812345678';

DROP INDEX idx_customers_phone ON customers;

-- ============================================================================
-- PART 10 - DATA QUALITY CHECKS (used by the test phase)
-- ============================================================================

-- 10.1 Inventory equals purchases minus sales for every product
SELECT COUNT(*) AS stock_mismatches
FROM (
    SELECT i.product_id,
           i.available_quantity,
           COALESCE((SELECT SUM(pu.quantity) FROM purchases AS pu WHERE pu.product_id = i.product_id), 0)
         - COALESCE((SELECT SUM(s.quantity)  FROM sales     AS s  WHERE s.product_id  = i.product_id), 0) AS computed
    FROM inventory AS i
) AS check_stock
WHERE available_quantity <> computed;

-- 10.2 Every sale has a payment and a shipment
SELECT (SELECT COUNT(*) FROM sales AS s
        LEFT JOIN payments AS p ON p.sale_id = s.sale_id
        WHERE p.payment_id IS NULL) AS sales_without_payment,
       (SELECT COUNT(*) FROM sales AS s
        LEFT JOIN shipments AS sh ON sh.sale_id = s.sale_id
        WHERE sh.shipment_id IS NULL) AS sales_without_shipment;

-- 10.3 Every purchase has a payment
SELECT COUNT(*) AS purchases_without_payment
FROM purchases AS pu
LEFT JOIN payments AS p ON p.purchase_id = pu.purchase_id
WHERE p.payment_id IS NULL;

-- 10.4 No sale was made below its purchase cost and all prices are positive
SELECT SUM(s.selling_price < p.purchase_price) AS sales_below_cost,
       MIN(s.selling_price) AS min_selling_price
FROM sales AS s
JOIN products AS p ON p.product_id = s.product_id;

-- 10.5 Payments always reference exactly one sale or one purchase
SELECT COUNT(*) AS invalid_payment_references
FROM payments
WHERE NOT ((sale_id IS NOT NULL AND purchase_id IS NULL)
        OR (sale_id IS NULL AND purchase_id IS NOT NULL));
