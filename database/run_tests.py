#!/usr/bin/env python3
"""
run_tests.py
------------
Quality-control script for the Laptop Inventory and Sales Management System.

It rebuilds the database from the SQL scripts and checks that

  1. schema.sql, sample_data.sql, indexes.sql and queries.sql execute without error
  2. all 8 tables, 3 views and the expected number of rows exist
  3. the sample data is consistent (stock = purchases - sales, no orphans)
  4. the integrity constraints actually reject invalid data
     (foreign key, CHECK, UNIQUE, ENUM, XOR payment reference)

Usage:
    python3 database/run_tests.py --socket /tmp/mysqld.sock      (or --host/--port)
Writes documentation/test_results.txt
"""

import argparse
import subprocess
import sys

import pymysql

EXPECTED_TABLES = ["customers", "inventory", "payments", "products", "purchases",
                   "sales", "shipments", "suppliers"]
EXPECTED_VIEWS = ["v_low_stock", "v_sales_profit", "v_warranty_status"]

results = []


def record(name, ok, detail=""):
    results.append((name, ok, detail))
    print(("PASS  " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""))


def run_mysql(args, sql_file=None, sql_text=None, database=None):
    cmd = ["mysql", *args]
    if database:
        cmd.append(database)
    if sql_file:
        with open(sql_file, "rb") as fh:
            p = subprocess.run(cmd, stdin=fh, capture_output=True)
    else:
        p = subprocess.run(cmd, input=sql_text.encode(), capture_output=True)
    return p.returncode, p.stderr.decode(errors="replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--socket", default=None)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3306)
    ap.add_argument("--user", default="root")
    ap.add_argument("--password", default="")
    args = ap.parse_args()

    mysql_args = [f"--user={args.user}"]
    if args.password:
        mysql_args.append(f"--password={args.password}")
    if args.socket:
        mysql_args.append(f"--socket={args.socket}")
    else:
        mysql_args += [f"--host={args.host}", f"--port={args.port}"]

    conn_kwargs = dict(user=args.user, password=args.password, autocommit=True,
                       charset="utf8mb4", database="laptop_management")
    if args.socket:
        conn_kwargs["unix_socket"] = args.socket
    else:
        conn_kwargs.update(host=args.host, port=args.port)

    # ---- 1. rebuild the database from the scripts ---------------------------
    for label, path, db in [
        ("schema.sql", "database/schema.sql", None),
        ("sample_data.sql", "database/sample_data.sql", "laptop_management"),
        ("indexes.sql", "database/indexes.sql", "laptop_management"),
    ]:
        rc, err = run_mysql(mysql_args, sql_file=path, database=db)
        record(f"{label} executes", rc == 0, err.strip()[:200])

    rc, err = run_mysql(mysql_args, sql_file="database/queries.sql",
                        database="laptop_management")
    record("queries.sql executes", rc == 0, err.strip()[:200])

    conn = pymysql.connect(**conn_kwargs)
    cur = conn.cursor()

    # ---- 2. objects and row counts -----------------------------------------
    cur.execute("SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE' "
                "ORDER BY table_name")
    tables = [r[0] for r in cur.fetchall()]
    record("8 base tables exist", tables == EXPECTED_TABLES, ", ".join(tables))

    cur.execute("SELECT table_name FROM information_schema.views "
                "WHERE table_schema = DATABASE() ORDER BY table_name")
    views = [r[0] for r in cur.fetchall()]
    record("3 views exist", views == EXPECTED_VIEWS, ", ".join(views))

    cur.execute("SELECT COUNT(*) FROM information_schema.referential_constraints "
                "WHERE constraint_schema = DATABASE()")
    fk_count = cur.fetchone()[0]
    record("foreign keys defined", fk_count == 8, f"{fk_count} foreign keys")

    cur.execute("SELECT COUNT(*) FROM information_schema.check_constraints "
                "WHERE constraint_schema = DATABASE()")
    check_count = cur.fetchone()[0]
    record("CHECK constraints defined", check_count >= 12, f"{check_count} check constraints")

    counts = {}
    for t in EXPECTED_TABLES:
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        counts[t] = cur.fetchone()[0]
    expected_min = {"suppliers": 12, "products": 150, "inventory": 150,
                    "purchases": 500, "customers": 800, "sales": 21000,
                    "payments": 21000, "shipments": 21000}
    ok = all(counts[t] >= expected_min[t] for t in expected_min)
    record("row counts", ok, ", ".join(f"{k}={v}" for k, v in counts.items()))

    # ---- 3. data consistency ------------------------------------------------
    cur.execute("""
        SELECT COUNT(*) FROM (
          SELECT i.product_id, i.available_quantity,
                 COALESCE((SELECT SUM(pu.quantity) FROM purchases pu WHERE pu.product_id = i.product_id),0)
               - COALESCE((SELECT SUM(s.quantity)  FROM sales s   WHERE s.product_id  = i.product_id),0) AS computed
          FROM inventory i
        ) x WHERE available_quantity <> computed
    """)
    record("inventory = purchases - sales for every product", cur.fetchone()[0] == 0)

    cur.execute("""SELECT COUNT(*) FROM sales s LEFT JOIN payments p ON p.sale_id = s.sale_id
                   WHERE p.payment_id IS NULL""")
    record("every sale has a payment", cur.fetchone()[0] == 0)

    cur.execute("""SELECT COUNT(*) FROM sales s LEFT JOIN shipments sh ON sh.sale_id = s.sale_id
                   WHERE sh.shipment_id IS NULL""")
    record("every sale has a shipment", cur.fetchone()[0] == 0)

    cur.execute("""SELECT COUNT(*) FROM purchases pu LEFT JOIN payments p ON p.purchase_id = pu.purchase_id
                   WHERE p.payment_id IS NULL""")
    record("every purchase has a payment", cur.fetchone()[0] == 0)

    cur.execute("""SELECT COUNT(*) FROM sales s JOIN products p ON p.product_id = s.product_id
                   WHERE s.selling_price < p.purchase_price""")
    record("no sale below purchase cost", cur.fetchone()[0] == 0)

    cur.execute("SELECT COUNT(*) FROM v_low_stock")
    low = cur.fetchone()[0]
    record("low-stock view returns products", low > 0, f"{low} products")

    cur.execute("SELECT warranty_status, COUNT(*) FROM v_warranty_status GROUP BY warranty_status")
    warranty = dict(cur.fetchall())
    record("warranty view classifies products",
           set(warranty) == {"Active", "Expired", "Expiring Soon"},
           str(warranty))

    cur.execute("SELECT ROUND(SUM(revenue),2), ROUND(SUM(gross_profit),2) FROM v_sales_profit")
    revenue, profit = cur.fetchone()
    record("profit view computes revenue and profit", revenue > 0 and profit > 0,
           f"revenue={revenue} profit={profit}")

    # ---- 4. constraint enforcement (negative tests) -------------------------
    negative = [
        ("foreign key rejects unknown product",
         "INSERT INTO sales (customer_id, product_id, quantity, selling_price, sale_date) "
         "VALUES (1, 9999, 1, 100.00, '2026-12-01')", 1452),
        ("CHECK rejects non-positive quantity",
         "INSERT INTO sales (customer_id, product_id, quantity, selling_price, sale_date) "
         "VALUES (1, 1, 0, 100.00, '2026-12-01')", 3819),
        ("CHECK rejects negative price",
         "INSERT INTO products (brand, model, cpu, gpu, ram_gb, storage_gb, condition_type, "
         "purchase_price, selling_price, warranty_start, warranty_end) VALUES "
         "('Test', 'Test', 'CPU', 'GPU', 8, 256, 'New', -1, 100, '2026-01-01', '2027-01-01')", 3819),
        ("CHECK rejects warranty end before start",
         "INSERT INTO products (brand, model, cpu, gpu, ram_gb, storage_gb, condition_type, "
         "purchase_price, selling_price, warranty_start, warranty_end) VALUES "
         "('Test', 'Test2', 'CPU', 'GPU', 8, 256, 'New', 100, 200, '2026-06-01', '2026-01-01')", 3819),
        ("UNIQUE rejects duplicate product configuration", None, 1062),
        ("ENUM rejects unknown condition",
         "INSERT INTO products (brand, model, cpu, gpu, ram_gb, storage_gb, condition_type, "
         "purchase_price, selling_price, warranty_start, warranty_end) VALUES "
         "('Test', 'Test3', 'CPU', 'GPU', 8, 256, 'Broken', 100, 200, '2026-01-01', '2027-01-01')", 1265),
        ("CHECK rejects payment linked to a sale and a purchase",
         "INSERT INTO payments (sale_id, purchase_id, amount, payment_date, payment_method, payment_status) "
         "VALUES (1, 1, 100, '2026-12-01', 'Cash', 'Paid')", 3819),
        ("CHECK rejects payment linked to neither",
         "INSERT INTO payments (sale_id, purchase_id, amount, payment_date, payment_method, payment_status) "
         "VALUES (NULL, NULL, 100, '2026-12-01', 'Cash', 'Paid')", 3819),
        ("UNIQUE rejects duplicate tracking number",
         "INSERT INTO shipments (sale_id, shipping_company, tracking_number, shipping_date, delivery_status) "
         "SELECT 1, 'SF Express', tracking_number, '2026-12-01', 'Preparing' FROM shipments WHERE shipment_id=1", 1062),
        ("FK RESTRICT rejects deleting a customer with sales",
         "DELETE FROM customers WHERE customer_id = (SELECT customer_id FROM sales LIMIT 1)", 1451),
        ("FK RESTRICT rejects deleting a product used in sales",
         "DELETE FROM products WHERE product_id = (SELECT product_id FROM sales LIMIT 1)", 1451),
    ]
    # build the duplicate-product statement from an existing row
    cur.execute("SELECT brand, model, cpu, ram_gb, storage_gb, condition_type FROM products WHERE product_id = 1")
    b, m, c, r, st, cond = cur.fetchone()
    dup_sql = ("INSERT INTO products (brand, model, cpu, gpu, ram_gb, storage_gb, condition_type, "
               "purchase_price, selling_price, warranty_start, warranty_end) VALUES "
               f"('{b}', '{m}', '{c}', 'Test GPU', {r}, {st}, '{cond}', 100, 200, '2026-01-01', '2027-01-01')")
    negative = [(n, dup_sql if q is None else q, code) for (n, q, code) in negative]

    for name, sql, expected_code in negative:
        try:
            cur.execute(sql)
            record(name, False, "statement unexpectedly succeeded")
        except pymysql.MySQLError as exc:
            code = exc.args[0]
            record(name, code == expected_code, f"error {code}")

    conn.close()

    # ---- summary -------------------------------------------------------------
    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    lines = [f"Database test run - {passed}/{total} checks passed", ""]
    for name, ok, detail in results:
        lines.append(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))
    lines.append("")
    lines.append("Row counts: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
    lines.append(f"Views: low_stock={low}, warranty={warranty}, revenue={revenue}, gross_profit={profit}")

    with open("documentation/test_results.txt", "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines[:1]))
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
