# Laptop Inventory and Sales Management System

A relational database project for the **Database Fundamentals & Systems** course at
**Nanjing University of Information Science & Technology (NUIST)**.

The project models the complete business process of a company that buys laptops from
suppliers, stores them in inventory, sells them to customers, records payments and
tracks shipments. Everything is implemented in **MySQL 8.0** with plain SQL — no
application layer, no frontend.

---

## Table of contents

- [Project overview](#project-overview)
- [Objectives](#objectives)
- [Database architecture](#database-architecture)
- [Tables and relationships](#tables-and-relationships)
- [SQL features implemented](#sql-features-implemented)
- [Repository structure](#repository-structure)
- [Technologies used](#technologies-used)
- [Installation and database import](#installation-and-database-import)
- [Running the SQL scripts](#running-the-sql-scripts)
- [Performance analysis](#performance-analysis)
- [Course report](#course-report)
- [Project contributors](#project-contributors)

---

## Project overview

The database `laptop_management` supports the daily operations of a laptop reseller:

1. **Purchasing** — purchase lots are received from 12 suppliers and recorded with
   quantity, date and actual unit cost.
2. **Inventory** — each product has a single inventory row with the quantity on hand
   and a minimum stock threshold. A view flags products that fall below that
   threshold.
3. **Sales** — sales orders are recorded per product line with the unit price
   actually charged.
4. **Payments** — incoming payments (from customers) and outgoing payments (to
   suppliers) share one table; each payment refers to exactly one sale or one
   purchase.
5. **Shipments** — every sale is delivered by a shipping company with a tracking
   number and a delivery status.
6. **Warranty** — each product carries a warranty start and end date; a view
   classifies it as `Active`, `Expiring Soon` or `Expired`.
7. **Analysis** — revenue, cost of goods sold, gross profit, best-selling brands and
   monthly summaries are produced with SQL aggregates and views.

The sample dataset is realistic and internally consistent: 150 laptop products from
Lenovo, ASUS, Acer, Dell, HP and MSI, 800 customers, 532 purchase lots,
21,100 sales, 21,632 payments and 21,100 shipments (45,324 rows in total).

## Objectives

- Design a normalized (3NF / BCNF) relational schema for a small distribution business.
- Implement it in MySQL with primary keys, foreign keys, `UNIQUE`, `CHECK` and `ENUM`
  constraints and suitable data types (`DECIMAL` for money, `DATE` for dates).
- Implement the three required business features (low-stock alert, warranty tracking,
  sales and profit analysis) in SQL only.
- Provide a reproducible dataset generator and a full set of executable SQL scripts.
- Measure and explain the effect of indexing and query rewriting on real data.

## Database architecture

```
suppliers --1:N--> purchases <--N:1-- products --1:1--> inventory
                        |                |
                        | 1:N            | 1:N
                        v                v
                     payments <--1:N--  sales --1:N--> shipments
                                         ^
                                         | N:1
                                      customers
```

- `payments` is a **single table for two relationships** (`sale_id` XOR `purchase_id`),
  enforced by `CHECK chk_payments_reference`. This avoids two almost identical tables
  and keeps the schema at eight tables.
- `inventory` is 1:1 with `products` (`UNIQUE (product_id)`) because stock is a
  property of a product, not a separate business entity.
- Money is stored as `DECIMAL(10,2)` / `DECIMAL(12,2)`; no floating point is used.
- All tables use `ENGINE=InnoDB` and `utf8mb4`.

## Tables and relationships

| Table | Primary key | Business meaning | Main relationships |
|---|---|---|---|
| `suppliers` | `supplier_id` | companies that supply laptops | 1:N `purchases` |
| `products` | `product_id` | laptop model, specification, prices, warranty | 1:N `purchases`, 1:N `sales`, 1:1 `inventory` |
| `inventory` | `inventory_id` | stock on hand and reorder threshold | N:1 `products` (unique) |
| `purchases` | `purchase_id` | purchase lot from a supplier | N:1 `suppliers`, N:1 `products`, 1:N `payments` |
| `customers` | `customer_id` | buyers (individual or corporate) | 1:N `sales` |
| `sales` | `sale_id` | sales order line (one product) | N:1 `customers`, N:1 `products`, 1:N `payments`, 1:N `shipments` |
| `payments` | `payment_id` | money received (sale) or paid (purchase) | N:1 `sales` XOR N:1 `purchases` |
| `shipments` | `shipment_id` | delivery of a sale | N:1 `sales` |

Views:

| View | Purpose |
|---|---|
| `v_low_stock` | products with `available_quantity < min_stock_threshold`, shortage and alert level |
| `v_warranty_status` | warranty state (`Active` / `Expiring Soon` / `Expired`) and days remaining |
| `v_sales_profit` | revenue, cost of goods and gross profit per sale line |

## SQL features implemented

`database/queries.sql` demonstrates: `CREATE DATABASE`, `CREATE TABLE` (temporary
table), `INSERT`, `SELECT`, `UPDATE`, `DELETE`, `WHERE`, `ORDER BY`, `LIMIT`,
`GROUP BY`, `HAVING`, `INNER JOIN`, `LEFT JOIN`, aggregate functions, subqueries
(scalar, correlated, `NOT EXISTS`, derived tables), view creation, index creation and
`EXPLAIN`.

The ten required business queries are implemented in Part 7 of `queries.sql`:
available laptops, low-stock products, sales of one customer, total revenue, total
profit, best-selling brand, monthly sales, expired warranties, purchase history of a
supplier, shipment statuses.

## Repository structure

```
Laptop-Management-System/
├── database/
│   ├── schema.sql                 8 tables, constraints, 3 views
│   ├── sample_data.sql            reproducible dataset (generated)
│   ├── queries.sql                DDL/DML demo, joins, aggregates, 10 business queries
│   ├── indexes.sql                secondary indexes used by reporting
│   └── generate_sample_data.py    generator that produced sample_data.sql
├── documentation/
│   ├── ER_diagram.png             full crow's-foot ER diagram (all attributes)
│   ├── ER_diagram_report.png      simplified ER diagram used in the report
│   ├── er_diagram.py              script that draws the full diagram
│   ├── er_diagram_report.py       script that draws the simplified diagram
│   ├── test_results.txt           output of the last test run (28/28)
│   ├── database_design.md         design decisions, normalization, constraints
│   └── project_documentation.md   requirements, implementation notes, test log
├── performance/
│   ├── performance_tests.sql      benchmark queries and EXPLAIN plans
│   ├── run_benchmark.py           automated with/without-index measurements
│   ├── performance_results.md     measured results and analysis
│   ├── results.csv                raw measurements
│   └── results.json               raw measurements + environment
├── report/
│   ├── course_report.docx         academic course report (editable)
│   ├── course_report.pdf          PDF version
│   ├── build_report.py            script that builds the DOCX and the TOC
│   └── toc_pages.json             heading -> page map measured from the PDF
└── README.md
```

## Technologies used

- MySQL 8.0.46 (InnoDB, `utf8mb4`, CHECK constraints, views, `EXPLAIN`)
- SQL (DDL, DML, joins, aggregates, subqueries, indexes)
- Python 3.12 for the dataset generator, the benchmark driver and the ER diagram
  (PyMySQL, Pillow)
- python-docx + LibreOffice for the course report

## Installation and database import

```bash
# 1. clone the repository
git clone https://github.com/Houssam-re/Laptop-Management-System.git
cd Laptop-Management-System

# 2. create the schema (drops and recreates the database)
mysql -u root -p < database/schema.sql

# 3. load the sample data (45,324 rows, ~2 seconds)
mysql -u root -p laptop_management < database/sample_data.sql

# 4. create the secondary indexes
mysql -u root -p laptop_management < database/indexes.sql
```

The scripts use the database name `laptop_management` and require MySQL 8.0.16 or
later (CHECK constraints are enforced from that version).

To regenerate the sample data (optional, the seed is fixed so the output is identical):

```bash
python3 database/generate_sample_data.py > database/sample_data.sql
```

## Running the SQL scripts

```bash
# all demonstrations and the ten business queries
mysql -u root -p --table laptop_management < database/queries.sql

# a single business query, for example the low-stock alert
mysql -u root -p --table laptop_management -e "SELECT * FROM v_low_stock ORDER BY shortage_quantity DESC;"
```

## Performance analysis

```bash
python3 -m pip install pymysql
python3 performance/run_benchmark.py --host 127.0.0.1 --port 3306 \
    --user root --password '' --database laptop_management \
    --iterations 20 --out performance/
```

The script measures each benchmark query with and without the secondary indexes,
records the InnoDB handler counters and the `EXPLAIN` plan, and writes
`performance/results.csv` / `results.json`. The measured values and their discussion
are in [`performance/performance_results.md`](performance/performance_results.md).

## Course report

`report/course_report.docx` (and the PDF version) contains the academic report:
introduction, database development and evolution, modern database technologies and
frontier research, requirements analysis, design, ER diagram and relational model,
implementation, SQL functionality, performance analysis with the real measurements,
conclusions and references.

## Project contributors

| Name | Student ID | Major | GitHub |
|---|---|---|---|
| Houssam Rekibi | 202453080096 | Computer Science and Technology | [@Houssam-re](https://github.com/Houssam-re) |
| Hossain Md Monour | 202453080099 | Computer Science and Technology | [@monour2162](https://github.com/monour2162) |

Tutor: 谈玲 (Ling Tan) — Nanjing University of Information Science & Technology.
