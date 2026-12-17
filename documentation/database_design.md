# Database Design

This document explains the conceptual and logical design of the
`laptop_management` database: entities, relationships, normalization, keys,
constraints and the reasoning behind each design decision.

---

## 1. Requirements summary

The database must support a company that buys laptops from suppliers, keeps them in
stock, sells them to customers, receives payments, pays suppliers and ships the sold
laptops. It must also answer three business questions in SQL:

| # | Requirement | Implementation |
|---|---|---|
| F1 | Identify products below the minimum stock threshold | view `v_low_stock` |
| F2 | Identify expired and active warranties | view `v_warranty_status` |
| F3 | Revenue, cost, gross profit, best-selling products/brands, monthly summaries | view `v_sales_profit` + aggregate queries |

## 2. Conceptual design (entities and attributes)

| Entity | Attributes (key attributes underlined in the ER diagram) | Notes |
|---|---|---|
| **supplier** | supplier_id, supplier_name, contact_person, phone, email, city, province, address, created_at | master data |
| **product** | product_id, brand, model, cpu, gpu, ram_gb, storage_gb, condition_type, purchase_price, selling_price, warranty_start, warranty_end | master data |
| **inventory** | inventory_id, product_id, available_quantity, min_stock_threshold, last_updated | stock state, one row per product |
| **purchase** | purchase_id, supplier_id, product_id, quantity, purchase_date, purchase_price | one product per lot |
| **customer** | customer_id, customer_name, phone, email, address, city, customer_type, created_at | master data |
| **sale** | sale_id, customer_id, product_id, quantity, selling_price, sale_date | one product per order |
| **payment** | payment_id, sale_id, purchase_id, amount, payment_date, payment_method, payment_status | refers to a sale **or** a purchase |
| **shipment** | shipment_id, sale_id, shipping_company, tracking_number, shipping_date, delivery_status | one or more per sale |

## 3. Relationships and cardinality

| Relationship | Cardinality | Foreign key | Rule |
|---|---|---|---|
| supplier supplies purchase | 1 : N | `purchases.supplier_id` | a purchase has exactly one supplier |
| product is purchased in purchase | 1 : N | `purchases.product_id` | a purchase lot contains one product |
| product is stocked as inventory | 1 : 1 | `inventory.product_id` (UNIQUE) | every product has exactly one stock row |
| customer places sale | 1 : N | `sales.customer_id` | a sale has exactly one customer |
| product is sold in sale | 1 : N | `sales.product_id` | a sale line contains one product |
| sale is paid by payment | 1 : N | `payments.sale_id` (nullable) | a sale may be paid in several installments |
| purchase is paid by payment | 1 : N | `payments.purchase_id` (nullable) | a purchase may be paid in several installments |
| sale is shipped in shipment | 1 : N | `shipments.sale_id` | a sale may be split into several shipments |

The two relationships of `payments` form an **exclusive (XOR) relationship**: a
payment row references either a sale or a purchase, never both and never neither.
This is enforced by

```sql
CONSTRAINT chk_payments_reference
    CHECK ((sale_id IS NOT NULL AND purchase_id IS NULL)
        OR (sale_id IS NULL AND purchase_id IS NOT NULL))
```

The alternative designs and the reasons for choosing this one are discussed in
section 6.

## 4. Relational schema

```
suppliers   (supplier_id PK, supplier_name UQ, contact_person, phone, email UQ,
             city, province, address, created_at)

products    (product_id PK, brand, model, cpu, gpu, ram_gb, storage_gb,
             condition_type, purchase_price, selling_price,
             warranty_start, warranty_end,
             UQ (brand, model, cpu, ram_gb, storage_gb, condition_type))

inventory   (inventory_id PK, product_id FK->products UQ, available_quantity,
             min_stock_threshold, last_updated)

purchases   (purchase_id PK, supplier_id FK->suppliers, product_id FK->products,
             quantity, purchase_date, purchase_price)

customers   (customer_id PK, customer_name, phone, email UQ, address, city,
             customer_type, created_at)

sales       (sale_id PK, customer_id FK->customers, product_id FK->products,
             quantity, selling_price, sale_date)

payments    (payment_id PK, sale_id FK->sales NULL, purchase_id FK->purchases NULL,
             amount, payment_date, payment_method, payment_status,
             CHECK sale_id XOR purchase_id)

shipments   (shipment_id PK, sale_id FK->sales, shipping_company,
             tracking_number UQ, shipping_date, delivery_status)
```

Views:

```
v_low_stock        (product_id, brand, model, condition_type, available_quantity,
                    min_stock_threshold, shortage_quantity, alert_level)
v_warranty_status  (product_id, brand, model, condition_type, warranty_start,
                    warranty_end, days_remaining, warranty_status)
v_sales_profit     (sale_id, sale_date, customer_id, customer_name, product_id,
                    brand, model, condition_type, quantity, selling_price, unit_cost,
                    revenue, cost_of_goods, gross_profit)
```

## 5. Normalization

### 5.1 First normal form (1NF)

Every attribute holds a single atomic value: there is no repeating group and no
list of values in a column (for example, a sale row does not contain a list of
products; a purchase row does not contain several products). `city` and `province`
are separated because they are used independently (customers are analysed by city).
`address` is kept as one text attribute because it is never filtered or grouped
on separately — a design choice that is revisited in section 6.4.

### 5.2 Second normal form (2NF)

All tables use a single-attribute surrogate primary key (`*_id`), therefore every
non-key attribute depends on the whole key and partial dependencies cannot occur.
The only composite key in the schema is the uniqueness constraint
`uq_products_config (brand, model, cpu, ram_gb, storage_gb, condition_type)`; it
is a candidate key, not a primary key, and all attributes of `products` depend on
the whole configuration.

### 5.3 Third normal form (3NF)

There are no transitive dependencies:

- Supplier data (name, contact, address) is stored only in `suppliers`; `purchases`
  stores only `supplier_id`.
- Product data (brand, model, specification, prices, warranty) is stored only in
  `products`; `sales`, `purchases` and `inventory` store only `product_id`.
- Customer data is stored only in `customers`; `sales` stores only `customer_id`.
- Derived values are **not** stored: the total of a sale (`quantity * selling_price`),
  the shortage (`min_stock_threshold - available_quantity`) and the profit are
  computed in queries and views. Storing them would create redundancy and the risk
  of inconsistency after an `UPDATE`.
- Stock is not stored in `products`. It depends on purchases and sales over time and
  changes independently of the product specification, so it is kept in `inventory`.

### 5.4 BCNF

Every determinant in the schema is a candidate key:

- in `products` the determinant of the unique key is the whole configuration, and
  `product_id` is the surrogate primary key;
- in `inventory` `product_id` is unique, so the 1:1 relationship is represented by a
  candidate key;
- in `payments` the only candidate key is `payment_id` (the pair
  (`sale_id`, `purchase_id`) is not a key because both columns are nullable and
  repeated payments per sale are allowed).

The schema is therefore in BCNF.

### 5.5 Deliberate exceptions

| Column | Why it looks redundant | Justification |
|---|---|---|
| `products.purchase_price` | also exists as `purchases.purchase_price` | `products.purchase_price` is the *reference cost* used for pricing and for the profit view; `purchases.purchase_price` is the *actual cost of a specific lot* (negotiated price, exchange rate). They describe different facts. A weighted-average cost would be more accurate for profit but requires a stored procedure or a nightly job, which is out of scope for this project. |
| `products.selling_price` | `sales.selling_price` exists | `products.selling_price` is the catalogue price; `sales.selling_price` is the price actually charged after a discount. Keeping both allows discount analysis. |
| `inventory.available_quantity` | derivable from purchases − sales | A derived aggregate would require scanning two large tables for every stock check; storing the current quantity is a standard, documented denormalization. The data consistency check in `queries.sql` (Part 10) verifies that the stored value equals purchases − sales. |

## 6. Key design decisions

### 6.1 One product per purchase and per sale

The project scope defines a purchase as a purchase lot of one product and a sale as
a sales order of one product. This keeps the schema at eight tables, as required.
For a real multi-line order the standard solution is to split the document into a
header (`sales`) and lines (`sale_items`) — this is described as future work in the
report (section 10).

### 6.2 `condition_type` instead of `condition`

`CONDITION` is a reserved word in MySQL (used by `DECLARE ... CONDITION`), so the
column is named `condition_type`. Using reserved words as identifiers requires
back-ticks everywhere and is error-prone.

### 6.3 ENUM instead of lookup tables

`condition_type`, `payment_method`, `payment_status`, `delivery_status` and
`customer_type` are `ENUM` columns. They keep the schema compact and readable and
enforce the allowed values at the database level. The trade-off is portability
(other DBMS do not implement MySQL ENUM in the same way) and the need to alter the
table to add a new value. For a course project with a fixed vocabulary this is
acceptable; lookup tables would be the alternative for a production system.

### 6.4 `address` as a single attribute

Splitting the address into street, district, city and province would add attributes
that are never queried individually except `city` (which is already separate).
`address` is only displayed, so it stays atomic for all practical purposes.

### 6.5 Surrogate keys

All tables use an integer surrogate key (`*_id`, `AUTO_INCREMENT`). Natural keys
such as `email` or `tracking_number` are additionally protected by `UNIQUE`
constraints, but they are not used as primary keys because they can change.

### 6.6 Foreign-key actions

- `ON UPDATE CASCADE` for master-data references (a product or customer identifier
  is an `INT UNSIGNED` and is not normally updated, but the cascade keeps
  references valid).
- `ON DELETE RESTRICT` for master data: a supplier, product or customer that has
  documents cannot be deleted, which preserves the history.
- `ON DELETE CASCADE` for `shipments.sale_id` (shipments are part of a sale).
- `payments.sale_id` and `payments.purchase_id` use the default `NO ACTION`:
  MySQL does not allow a referential action on a column that participates in a
  `CHECK` constraint (error 3823), and deleting a paid sale should be an explicit
  decision anyway.

### 6.7 Data types

| Data | Type | Reason |
|---|---|---|
| identifiers | `INT UNSIGNED` / `SMALLINT UNSIGNED` | compact, range is sufficient (150 products) |
| money | `DECIMAL(10,2)`, `DECIMAL(12,2)` for payment totals | exact arithmetic, no rounding errors |
| dates | `DATE` | no time of day is needed |
| short text | `VARCHAR(n)` with a size matched to the domain | avoids oversized columns |
| quantities | `SMALLINT UNSIGNED` / `INT UNSIGNED` | non-negative by type |
| RAM / storage | `TINYINT UNSIGNED` / `SMALLINT UNSIGNED` | values in GB |

## 7. Constraints implemented

| Table | Constraint | Purpose |
|---|---|---|
| suppliers | `uq_suppliers_name`, `uq_suppliers_email` | no duplicate supplier |
| suppliers | `chk_suppliers_phone` | phone format |
| products | `uq_products_config` | one row per configuration |
| products | `chk_products_purchase_price`, `chk_products_selling_price` | prices ≥ 0 |
| products | `chk_products_warranty_dates` | end date ≥ start date |
| products | `chk_products_ram`, `chk_products_storage` | positive capacities |
| inventory | `uq_inventory_product` | 1:1 with products |
| inventory | `chk_inventory_threshold` | threshold ≥ 0 |
| purchases | `chk_purchases_quantity`, `chk_purchases_price` | quantity > 0, price ≥ 0 |
| customers | `uq_customers_email` | e-mail is unique when present |
| customers | `chk_customers_phone` | phone format |
| sales | `chk_sales_quantity`, `chk_sales_price` | quantity > 0, price ≥ 0 |
| payments | `chk_payments_reference` | sale XOR purchase |
| payments | `chk_payments_amount` | amount > 0 |
| shipments | `uq_shipments_tracking` | tracking number is unique |
| shipments | `chk_shipments_tracking` | tracking number not empty |

## 8. ER diagram

![ER diagram](ER_diagram.png)

The diagram is generated by `documentation/er_diagram.py` (crow's-foot notation,
2400 × 1760 px).
