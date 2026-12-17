-- ============================================================================
-- File    : database/indexes.sql
-- Purpose : Secondary indexes added for the reporting and search workloads.
--
--           database/schema.sql deliberately keeps only primary keys, unique
--           keys and the indexes InnoDB creates automatically for foreign keys.
--           The indexes below are the "indexed" configuration that is compared
--           with the "non-indexed" configuration in
--           performance/performance_tests.sql and performance/run_benchmark.py.
--
-- Note    : run this file on a freshly loaded schema (schema.sql).
-- ============================================================================

USE laptop_management;

-- ---------------------------------------------------------------------------
-- products
-- ---------------------------------------------------------------------------
CREATE INDEX idx_products_brand         ON products (brand);
CREATE INDEX idx_products_price         ON products (selling_price);
CREATE INDEX idx_products_warranty_end  ON products (warranty_end);

-- ---------------------------------------------------------------------------
-- inventory
-- ---------------------------------------------------------------------------
CREATE INDEX idx_inventory_available    ON inventory (available_quantity);

-- ---------------------------------------------------------------------------
-- purchases
-- ---------------------------------------------------------------------------
CREATE INDEX idx_purchases_date         ON purchases (purchase_date);
CREATE INDEX idx_purchases_supplier_date ON purchases (supplier_id, purchase_date);

-- ---------------------------------------------------------------------------
-- customers
-- ---------------------------------------------------------------------------
CREATE INDEX idx_customers_name         ON customers (customer_name);
CREATE INDEX idx_customers_city         ON customers (city);

-- ---------------------------------------------------------------------------
-- sales
--   * idx_sales_date        : monthly / date-range reporting
--   * idx_sales_product_date: per-product time series (best sellers over time)
--   * idx_sales_covering    : covering index for revenue and profit aggregates
--                             (sale_date, quantity, selling_price + PK product_id)
-- ---------------------------------------------------------------------------
CREATE INDEX idx_sales_date         ON sales (sale_date);
CREATE INDEX idx_sales_product_date ON sales (product_id, sale_date);
CREATE INDEX idx_sales_covering     ON sales (sale_date, product_id, quantity, selling_price);

-- ---------------------------------------------------------------------------
-- payments
-- ---------------------------------------------------------------------------
CREATE INDEX idx_payments_date        ON payments (payment_date);
-- composite index: reporting filters payment_status together with a date range
CREATE INDEX idx_payments_status_date ON payments (payment_status, payment_date);

-- ---------------------------------------------------------------------------
-- shipments
-- ---------------------------------------------------------------------------
CREATE INDEX idx_shipments_status ON shipments (delivery_status);
