#!/usr/bin/env python3
"""
run_benchmark.py
----------------
Measures the query performance of the Laptop Inventory and Sales Management
System in two configurations:

    * without_indexes : only the primary keys, unique keys and the indexes that
                        InnoDB creates automatically for foreign keys exist
    * with_indexes    : all secondary indexes from database/indexes.sql exist

For every benchmark query the script records
    * median / mean / min / max execution time over N iterations (warm cache),
    * the InnoDB handler counters (rows read through indexes vs. full scans),
    * the EXPLAIN plan (access type, key, rows, Extra).

Two query-optimisation pairs (B8, B9) are measured on the indexed database:
a non-sargable / correlated formulation and its rewritten equivalent.

Requirements: Python 3.9+, PyMySQL
Usage:
    python3 performance/run_benchmark.py \
        --host 127.0.0.1 --port 3306 --user root --password '' \
        --database laptop_management --iterations 30 --out performance/
"""

import argparse
import csv
import json
import os
import re
import statistics
import time

import pymysql


# ---------------------------------------------------------------------------
# benchmark queries
# ---------------------------------------------------------------------------

BENCHMARKS = [
    {
        "id": "B1",
        "title": "Product lookup by brand and price range",
        "sql": ("SELECT product_id, model, selling_price FROM products "
                "WHERE brand = 'Lenovo' AND selling_price < 800 "
                "ORDER BY selling_price"),
    },
    {
        "id": "B2",
        "title": "One month of sales aggregated",
        "sql": ("SELECT COUNT(*) AS orders, SUM(quantity) AS units, "
                "SUM(quantity * selling_price) AS revenue FROM sales "
                "WHERE sale_date BETWEEN '2026-06-01' AND '2026-06-30'"),
    },
    {
        "id": "B3",
        "title": "Ten most recent sales (ORDER BY ... LIMIT)",
        "sql": ("SELECT sale_id, sale_date, product_id, quantity, selling_price "
                "FROM sales ORDER BY sale_date DESC LIMIT 10"),
    },
    {
        "id": "B4",
        "title": "Shipment count by delivery status",
        "sql": ("SELECT COUNT(*) FROM shipments "
                "WHERE delivery_status = 'In Transit'"),
    },
    {
        "id": "B5",
        "title": "Paid payments in a two-month window",
        "sql": ("SELECT COUNT(*) AS payments, SUM(amount) AS total FROM payments "
                "WHERE payment_date BETWEEN '2026-10-01' AND '2026-11-30' "
                "AND payment_status = 'Paid'"),
    },
    {
        "id": "B6",
        "title": "JOIN: revenue by brand for 2026 (sales x products)",
        "sql": ("SELECT p.brand, COUNT(*) AS orders, "
                "SUM(s.quantity * s.selling_price) AS revenue "
                "FROM sales AS s JOIN products AS p ON p.product_id = s.product_id "
                "WHERE s.sale_date >= '2026-01-01' GROUP BY p.brand"),
    },
    {
        "id": "B7",
        "title": "Customer prefix search",
        "sql": ("SELECT customer_id, customer_name FROM customers "
                "WHERE customer_name LIKE 'Wang%'"),
    },
    {
        "id": "BX1",
        "title": "JOIN: revenue by customer city (sales x customers x products)",
        "sql": ("SELECT c.city, COUNT(*) AS orders, "
                "SUM(s.quantity * s.selling_price) AS revenue "
                "FROM sales AS s "
                "JOIN customers AS c ON c.customer_id = s.customer_id "
                "JOIN products  AS p ON p.product_id  = s.product_id "
                "WHERE s.sale_date >= '2025-01-01' GROUP BY c.city"),
    },
]

# optimisation pairs: measured with the full index set
OPTIMISATIONS = [
    {
        "id": "B8a",
        "title": "Sales count for June 2026 - non-sargable DATE_FORMAT predicate",
        "sql": ("SELECT COUNT(*) FROM sales "
                "WHERE DATE_FORMAT(sale_date, '%Y-%m') = '2026-06'"),
    },
    {
        "id": "B8b",
        "title": "Sales count for June 2026 - equivalent sargable range predicate",
        "sql": ("SELECT COUNT(*) FROM sales "
                "WHERE sale_date >= '2026-06-01' AND sale_date < '2026-07-01'"),
    },
    {
        "id": "B9a",
        "title": "Revenue per customer - correlated scalar subquery",
        "sql": ("SELECT c.customer_id, "
                "(SELECT SUM(s.quantity * s.selling_price) FROM sales AS s "
                " WHERE s.customer_id = c.customer_id) AS revenue "
                "FROM customers AS c"),
    },
    {
        "id": "B9b",
        "title": "Revenue per customer - LEFT JOIN + GROUP BY rewrite",
        "sql": ("SELECT c.customer_id, "
                "SUM(s.quantity * s.selling_price) AS revenue "
                "FROM customers AS c "
                "LEFT JOIN sales AS s ON s.customer_id = c.customer_id "
                "GROUP BY c.customer_id"),
    },
]

HANDLER_KEYS = [
    "Handler_read_first", "Handler_read_key", "Handler_read_last",
    "Handler_read_next", "Handler_read_prev", "Handler_read_rnd",
    "Handler_read_rnd_next",
]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def read_index_definitions(path):
    """Return [(index_name, table_name, definition_sql)] from indexes.sql."""
    sql = open(path, encoding="utf-8").read()
    pattern = re.compile(r"^(CREATE INDEX\s+(\w+)\s+ON\s+(\w+)\s*\([^;]+);", re.M)
    return [(m.group(2), m.group(3), m.group(1).strip()) for m in pattern.finditer(sql)]


def index_exists(cur, table, name):
    cur.execute(
        "SELECT COUNT(*) FROM information_schema.statistics "
        "WHERE table_schema = DATABASE() AND table_name = %s AND index_name = %s",
        (table, name),
    )
    return cur.fetchone()[0] > 0


def handler_snapshot(cur):
    cur.execute("SHOW SESSION STATUS WHERE Variable_name LIKE 'Handler_read%'")
    return {k: int(v) for k, v in cur.fetchall()}


def explain(cur, sql):
    cur.execute("EXPLAIN " + sql)
    cols = [d[0] for d in cur.description]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    return rows


def run_once(cur, sql):
    before = handler_snapshot(cur)
    cur.execute(sql)
    cur.fetchall()
    after = handler_snapshot(cur)
    delta = {k: after.get(k, 0) - before.get(k, 0) for k in HANDLER_KEYS}
    return delta


def measure(cur, sql, iterations):
    for _ in range(2):                       # warm-up
        cur.execute(sql)
        cur.fetchall()

    times = []
    deltas = []
    for _ in range(iterations):
        before = handler_snapshot(cur)
        t0 = time.perf_counter()
        cur.execute(sql)
        cur.fetchall()
        times.append((time.perf_counter() - t0) * 1000.0)
        after = handler_snapshot(cur)
        deltas.append({k: after.get(k, 0) - before.get(k, 0) for k in HANDLER_KEYS})

    rows_explained = explain(cur, sql)
    main = rows_explained[0]

    # median handler deltas (stable across iterations)
    med = {k: int(statistics.median([d[k] for d in deltas])) for k in HANDLER_KEYS}

    return {
        "median_ms": round(statistics.median(times), 3),
        "mean_ms": round(statistics.mean(times), 3),
        "min_ms": round(min(times), 3),
        "max_ms": round(max(times), 3),
        "handler": med,
        "explain_type": main.get("type"),
        "explain_key": main.get("key"),
        "explain_rows": main.get("rows"),
        "explain_filtered": main.get("filtered"),
        "explain_extra": main.get("Extra"),
        "explain_tables": "; ".join(
            f"{r.get('table')}:{r.get('type')}:{r.get('key')}:{r.get('rows')}"
            for r in rows_explained
        ),
    }


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3306)
    ap.add_argument("--user", default="root")
    ap.add_argument("--password", default="")
    ap.add_argument("--socket", default=None)
    ap.add_argument("--database", default="laptop_management")
    ap.add_argument("--indexes", default="database/indexes.sql")
    ap.add_argument("--iterations", type=int, default=30)
    ap.add_argument("--out", default="performance")
    args = ap.parse_args()

    conn_kwargs = dict(user=args.user, password=args.password,
                       database=args.database, autocommit=True,
                       charset="utf8mb4")
    if args.socket:
        conn_kwargs["unix_socket"] = args.socket
    else:
        conn_kwargs.update(host=args.host, port=args.port)

    conn = pymysql.connect(**conn_kwargs)
    cur = conn.cursor()

    index_defs = read_index_definitions(args.indexes)
    print(f"Indexes in {args.indexes}: {len(index_defs)}")

    results = []

    def run_suite(config):
        for b in BENCHMARKS:
            r = measure(cur, b["sql"], args.iterations)
            results.append({"query_id": b["id"], "title": b["title"],
                            "config": config, **r})
            print(f"{config:16s} {b['id']:4s} median={r['median_ms']:8.3f} ms "
                  f"key={r['explain_key']} rows={r['explain_rows']}")

    # ---- configuration 1: without the secondary indexes ---------------------
    for name, table, _definition in index_defs:
        if index_exists(cur, table, name):
            cur.execute(f"DROP INDEX {name} ON {table}")
    cur.execute("ANALYZE TABLE products, inventory, purchases, sales, customers, payments, shipments")
    cur.fetchall()
    run_suite("without_indexes")

    # ---- configuration 2: with the secondary indexes ------------------------
    for name, table, definition in index_defs:
        if not index_exists(cur, table, name):
            cur.execute(definition)
    cur.execute("ANALYZE TABLE products, inventory, purchases, sales, customers, payments, shipments")
    cur.fetchall()
    run_suite("with_indexes")

    # ---- optimisation pairs (indexed database) ------------------------------
    for b in OPTIMISATIONS:
        r = measure(cur, b["sql"], args.iterations)
        results.append({"query_id": b["id"], "title": b["title"],
                        "config": "with_indexes", **r})
        print(f"{'optimisation':16s} {b['id']:4s} median={r['median_ms']:8.3f} ms "
              f"key={r['explain_key']} rows={r['explain_rows']}")

    # ---- environment --------------------------------------------------------
    cur.execute("SELECT VERSION(), @@version_comment, @@port, @@innodb_buffer_pool_size, "
                "@@innodb_page_size, @@optimizer_switch")
    row = cur.fetchone()
    env = {
        "mysql_version": row[0], "version_comment": row[1], "port": row[2],
        "innodb_buffer_pool_size_bytes": row[3], "innodb_page_size": row[4],
        "optimizer_switch": row[5], "iterations": args.iterations,
    }
    cur.execute(
        "SELECT table_name, table_rows, ROUND(data_length/1024/1024,2) AS data_mb, "
        "ROUND(index_length/1024/1024,2) AS index_mb "
        "FROM information_schema.tables WHERE table_schema = DATABASE() ORDER BY table_name"
    )
    env["tables"] = [
        {"table": r[0], "rows": r[1], "data_mb": float(r[2] or 0), "index_mb": float(r[3] or 0)}
        for r in cur.fetchall()
    ]

    os.makedirs(args.out, exist_ok=True)
    fieldnames = ["query_id", "title", "config", "median_ms", "mean_ms", "min_ms", "max_ms",
                  "handler_read_key", "handler_read_next", "handler_read_rnd_next",
                  "handler_read_first", "explain_type", "explain_key", "explain_rows",
                  "explain_filtered", "explain_extra", "explain_tables"]
    with open(os.path.join(args.out, "results.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in results:
            w.writerow({
                "query_id": r["query_id"], "title": r["title"], "config": r["config"],
                "median_ms": r["median_ms"], "mean_ms": r["mean_ms"],
                "min_ms": r["min_ms"], "max_ms": r["max_ms"],
                "handler_read_key": r["handler"]["Handler_read_key"],
                "handler_read_next": r["handler"]["Handler_read_next"],
                "handler_read_rnd_next": r["handler"]["Handler_read_rnd_next"],
                "handler_read_first": r["handler"]["Handler_read_first"],
                "explain_type": r["explain_type"], "explain_key": r["explain_key"],
                "explain_rows": r["explain_rows"], "explain_filtered": r["explain_filtered"],
                "explain_extra": r["explain_extra"], "explain_tables": r["explain_tables"],
            })

    with open(os.path.join(args.out, "results.json"), "w", encoding="utf-8") as f:
        json.dump({"environment": env, "results": results}, f, indent=2, default=str)

    print("\nEnvironment:", json.dumps(env, indent=2, default=str)[:1200])
    print(f"\nWrote {args.out}/results.csv and {args.out}/results.json")


if __name__ == "__main__":
    main()
