-- ============================================================================
-- Laptop Inventory and Sales Management System
-- File     : database/schema.sql
-- Purpose  : Create the database, the eight base tables, all integrity
--            constraints and the three analytical views used by the
--            low-stock alert, warranty tracking and sales/profit features.
-- Engine   : InnoDB  |  Charset: utf8mb4  |  MySQL 8.0.16+ (CHECK enforced)
-- Run with : mysql -u <user> -p < database/schema.sql
-- ============================================================================

DROP DATABASE IF EXISTS laptop_management;
CREATE DATABASE laptop_management
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

USE laptop_management;

-- ----------------------------------------------------------------------------
-- 1. suppliers  (master data: companies that supply laptops)
-- ----------------------------------------------------------------------------
CREATE TABLE suppliers (
    supplier_id    INT UNSIGNED     NOT NULL AUTO_INCREMENT,
    supplier_name  VARCHAR(100)     NOT NULL,
    contact_person VARCHAR(80)      NOT NULL,
    phone          VARCHAR(20)      NOT NULL,
    email          VARCHAR(100)     NOT NULL,
    city           VARCHAR(60)      NOT NULL,
    province       VARCHAR(60)      NOT NULL,
    address        VARCHAR(255)     NOT NULL,
    created_at     DATE             NOT NULL DEFAULT (CURRENT_DATE),
    PRIMARY KEY (supplier_id),
    UNIQUE KEY uq_suppliers_name (supplier_name),
    UNIQUE KEY uq_suppliers_email (email),
    CONSTRAINT chk_suppliers_phone CHECK (phone REGEXP '^[0-9+ -]{7,20}$')
) ENGINE = InnoDB
  COMMENT = 'Suppliers / wholesale distributors';

-- ----------------------------------------------------------------------------
-- 2. products  (master data: laptop models and their specification)
--    NOTE: "condition" is a reserved word in MySQL, therefore the column is
--          named condition_type.
-- ----------------------------------------------------------------------------
CREATE TABLE products (
    product_id      SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
    brand           VARCHAR(40)       NOT NULL,
    model           VARCHAR(80)       NOT NULL,
    cpu             VARCHAR(80)       NOT NULL,
    gpu             VARCHAR(80)       NOT NULL,
    ram_gb          TINYINT UNSIGNED  NOT NULL,
    storage_gb      SMALLINT UNSIGNED NOT NULL,
    condition_type  ENUM('New', 'Refurbished', 'Used') NOT NULL DEFAULT 'New',
    purchase_price  DECIMAL(10, 2)    NOT NULL,   -- reference / list purchase cost (USD)
    selling_price   DECIMAL(10, 2)    NOT NULL,   -- catalogue selling price (USD)
    warranty_start  DATE              NOT NULL,
    warranty_end    DATE              NOT NULL,
    PRIMARY KEY (product_id),
    UNIQUE KEY uq_products_config (brand, model, cpu, ram_gb, storage_gb, condition_type),
    CONSTRAINT chk_products_purchase_price CHECK (purchase_price >= 0),
    CONSTRAINT chk_products_selling_price  CHECK (selling_price  >= 0),
    CONSTRAINT chk_products_warranty_dates CHECK (warranty_end >= warranty_start),
    CONSTRAINT chk_products_ram            CHECK (ram_gb > 0),
    CONSTRAINT chk_products_storage        CHECK (storage_gb > 0)
) ENGINE = InnoDB
  COMMENT = 'Laptop products (brand, model, specification, warranty)';

-- ----------------------------------------------------------------------------
-- 3. inventory  (current stock on hand, one row per product - 1:1 with products)
-- ----------------------------------------------------------------------------
CREATE TABLE inventory (
    inventory_id        INT UNSIGNED      NOT NULL AUTO_INCREMENT,
    product_id          SMALLINT UNSIGNED NOT NULL,
    available_quantity  INT UNSIGNED      NOT NULL DEFAULT 0,
    min_stock_threshold INT UNSIGNED      NOT NULL DEFAULT 5,
    last_updated        DATE              NOT NULL DEFAULT (CURRENT_DATE),
    PRIMARY KEY (inventory_id),
    UNIQUE KEY uq_inventory_product (product_id),
    CONSTRAINT fk_inventory_product
        FOREIGN KEY (product_id) REFERENCES products (product_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_inventory_threshold CHECK (min_stock_threshold >= 0)
) ENGINE = InnoDB
  COMMENT = 'Stock level and reorder threshold per product';

-- ----------------------------------------------------------------------------
-- 4. purchases  (purchase lots received from suppliers - one product per lot)
-- ----------------------------------------------------------------------------
CREATE TABLE purchases (
    purchase_id    INT UNSIGNED      NOT NULL AUTO_INCREMENT,
    supplier_id    INT UNSIGNED      NOT NULL,
    product_id     SMALLINT UNSIGNED NOT NULL,
    quantity       SMALLINT UNSIGNED NOT NULL,
    purchase_date  DATE              NOT NULL,
    purchase_price DECIMAL(10, 2)    NOT NULL,   -- actual unit cost paid in this lot
    PRIMARY KEY (purchase_id),
    KEY idx_purchases_supplier (supplier_id),
    KEY idx_purchases_product (product_id),
    CONSTRAINT fk_purchases_supplier
        FOREIGN KEY (supplier_id) REFERENCES suppliers (supplier_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_purchases_product
        FOREIGN KEY (product_id) REFERENCES products (product_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_purchases_quantity CHECK (quantity > 0),
    CONSTRAINT chk_purchases_price    CHECK (purchase_price >= 0)
) ENGINE = InnoDB
  COMMENT = 'Purchase lots received from suppliers';

-- ----------------------------------------------------------------------------
-- 5. customers  (master data: buyers)
-- ----------------------------------------------------------------------------
CREATE TABLE customers (
    customer_id   INT UNSIGNED NOT NULL AUTO_INCREMENT,
    customer_name VARCHAR(100) NOT NULL,
    phone         VARCHAR(20)  NOT NULL,
    email         VARCHAR(100) NULL,
    address       VARCHAR(255) NOT NULL,
    city          VARCHAR(60)  NOT NULL,
    customer_type ENUM('Individual', 'Corporate') NOT NULL DEFAULT 'Individual',
    created_at    DATE         NOT NULL DEFAULT (CURRENT_DATE),
    PRIMARY KEY (customer_id),
    UNIQUE KEY uq_customers_email (email),
    CONSTRAINT chk_customers_phone CHECK (phone REGEXP '^[0-9+ -]{7,20}$')
) ENGINE = InnoDB
  COMMENT = 'Customers who buy laptops';

-- ----------------------------------------------------------------------------
-- 6. sales  (sales orders - one product line per sale)
--    selling_price is the unit price actually charged (after discount).
-- ----------------------------------------------------------------------------
CREATE TABLE sales (
    sale_id       INT UNSIGNED      NOT NULL AUTO_INCREMENT,
    customer_id   INT UNSIGNED      NOT NULL,
    product_id    SMALLINT UNSIGNED NOT NULL,
    quantity      SMALLINT UNSIGNED NOT NULL,
    selling_price DECIMAL(10, 2)    NOT NULL,
    sale_date     DATE              NOT NULL,
    PRIMARY KEY (sale_id),
    KEY idx_sales_customer (customer_id),
    KEY idx_sales_product (product_id),
    CONSTRAINT fk_sales_customer
        FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_sales_product
        FOREIGN KEY (product_id) REFERENCES products (product_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_sales_quantity CHECK (quantity > 0),
    CONSTRAINT chk_sales_price    CHECK (selling_price >= 0)
) ENGINE = InnoDB
  COMMENT = 'Sales transactions (one product per sale)';

-- ----------------------------------------------------------------------------
-- 7. payments  (money received from customers or paid to suppliers)
--    A payment refers to EITHER a sale OR a purchase, never both and never
--    neither; this exclusive relationship is enforced by chk_payments_reference.
-- ----------------------------------------------------------------------------
CREATE TABLE payments (
    payment_id     INT UNSIGNED   NOT NULL AUTO_INCREMENT,
    sale_id        INT UNSIGNED   NULL,
    purchase_id    INT UNSIGNED   NULL,
    amount         DECIMAL(12, 2) NOT NULL,
    payment_date   DATE           NOT NULL,
    payment_method ENUM('Cash', 'Bank Transfer', 'Credit Card', 'Debit Card', 'Online Payment') NOT NULL,
    payment_status ENUM('Pending', 'Paid', 'Failed', 'Refunded') NOT NULL DEFAULT 'Pending',
    PRIMARY KEY (payment_id),
    KEY idx_payments_sale (sale_id),
    KEY idx_payments_purchase (purchase_id),
    -- MySQL forbids any referential action (CASCADE / SET NULL) on a column that
    -- participates in a CHECK constraint, so these two foreign keys keep the
    -- default NO ACTION behaviour.  This is also the safer choice: a sale or a
    -- purchase that has been paid can only be removed after its payments.
    CONSTRAINT fk_payments_sale
        FOREIGN KEY (sale_id) REFERENCES sales (sale_id),
    CONSTRAINT fk_payments_purchase
        FOREIGN KEY (purchase_id) REFERENCES purchases (purchase_id),
    CONSTRAINT chk_payments_reference
        CHECK ((sale_id IS NOT NULL AND purchase_id IS NULL)
            OR (sale_id IS NULL AND purchase_id IS NOT NULL)),
    CONSTRAINT chk_payments_amount CHECK (amount > 0)
) ENGINE = InnoDB
  COMMENT = 'Incoming (sales) and outgoing (purchase) payments';

-- ----------------------------------------------------------------------------
-- 8. shipments  (delivery of a sale to the customer)
-- ----------------------------------------------------------------------------
CREATE TABLE shipments (
    shipment_id      INT UNSIGNED NOT NULL AUTO_INCREMENT,
    sale_id          INT UNSIGNED NOT NULL,
    shipping_company VARCHAR(60)  NOT NULL,
    tracking_number  VARCHAR(40)  NOT NULL,
    shipping_date    DATE         NOT NULL,
    delivery_status  ENUM('Preparing', 'In Transit', 'Delivered', 'Returned') NOT NULL DEFAULT 'Preparing',
    PRIMARY KEY (shipment_id),
    UNIQUE KEY uq_shipments_tracking (tracking_number),
    KEY idx_shipments_sale (sale_id),
    CONSTRAINT fk_shipments_sale
        FOREIGN KEY (sale_id) REFERENCES sales (sale_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_shipments_tracking CHECK (tracking_number <> '')
) ENGINE = InnoDB
  COMMENT = 'Shipments linked to sales';

-- ============================================================================
-- Analytical views (implement the three required business features in SQL)
-- ============================================================================

-- Feature 1: low-stock alert -------------------------------------------------
CREATE OR REPLACE VIEW v_low_stock AS
SELECT
    p.product_id,
    p.brand,
    p.model,
    p.condition_type,
    i.available_quantity,
    i.min_stock_threshold,
    (i.min_stock_threshold - i.available_quantity) AS shortage_quantity,
    CASE
        WHEN i.available_quantity = 0                      THEN 'Out of Stock'
        WHEN i.available_quantity < i.min_stock_threshold / 2 THEN 'Critical'
        ELSE 'Low'
    END AS alert_level
FROM products AS p
JOIN inventory AS i ON i.product_id = p.product_id
WHERE i.available_quantity < i.min_stock_threshold;

-- Feature 2: warranty tracking ------------------------------------------------
CREATE OR REPLACE VIEW v_warranty_status AS
SELECT
    p.product_id,
    p.brand,
    p.model,
    p.condition_type,
    p.warranty_start,
    p.warranty_end,
    DATEDIFF(p.warranty_end, CURRENT_DATE()) AS days_remaining,
    CASE
        WHEN p.warranty_end < CURRENT_DATE()                        THEN 'Expired'
        WHEN DATEDIFF(p.warranty_end, CURRENT_DATE()) <= 30         THEN 'Expiring Soon'
        ELSE 'Active'
    END AS warranty_status
FROM products AS p;

-- Feature 3: sales and profit per sale line -----------------------------------
CREATE OR REPLACE VIEW v_sales_profit AS
SELECT
    s.sale_id,
    s.sale_date,
    s.customer_id,
    c.customer_name,
    s.product_id,
    p.brand,
    p.model,
    p.condition_type,
    s.quantity,
    s.selling_price,
    p.purchase_price AS unit_cost,
    s.quantity * s.selling_price                        AS revenue,
    s.quantity * p.purchase_price                       AS cost_of_goods,
    s.quantity * (s.selling_price - p.purchase_price)   AS gross_profit
FROM sales AS s
JOIN products  AS p ON p.product_id  = s.product_id
JOIN customers AS c ON c.customer_id = s.customer_id;
