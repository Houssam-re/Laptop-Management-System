#!/usr/bin/env python3
"""
generate_sample_data.py
-----------------------
Deterministic generator for database/sample_data.sql.

The fixed random seed makes the generated dataset reproducible: re-running the
script produces exactly the same file.  The data is internally consistent:

  * inventory.available_quantity = SUM(purchases.quantity) - SUM(sales.quantity)
  * every sale has at least one payment record and one shipment record
  * every purchase has one outgoing payment record
  * every payment references either a sale or a purchase, never both
  * prices are rounded to cents and selling prices are above purchase prices

Usage:
    python3 database/generate_sample_data.py > database/sample_data.sql
"""

import random
from datetime import date, timedelta

random.seed(20261218)

START = date(2025, 1, 1)
END = date(2026, 12, 15)

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def d(s: str) -> date:
    y, m, dd = map(int, s.split("-"))
    return date(y, m, dd)


def money(x: float) -> str:
    return f"{x:.2f}"


def q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def rand_date(a: date, b: date) -> date:
    if b <= a:
        return a
    return a + timedelta(days=random.randint(0, (b - a).days))


# ---------------------------------------------------------------------------
# suppliers
# ---------------------------------------------------------------------------

SUPPLIERS = [
    ("Shenzhen Huaqiang Laptop Distribution Co., Ltd.", "Chen Wei", "+86-755-8321-4470", "sales@hqlaptop-dist.example.com", "Shenzhen", "Guangdong", "Room 2306, Huaqiang North Road, Futian District"),
    ("Guangzhou Tianhe IT Wholesale Co., Ltd.", "Lin Xiaoyu", "+86-20-3877-1125", "orders@th-itwholesale.example.com", "Guangzhou", "Guangdong", "No. 88 Tianhe Road, Tianhe District"),
    ("Shanghai Puxi Computer Trading Co., Ltd.", "Zhou Ming", "+86-21-5466-8802", "contact@pxicomputer.example.com", "Shanghai", "Shanghai", "Floor 12, 666 Changshou Road, Putuo District"),
    ("Beijing Zhongguancun Digital Supply Co., Ltd.", "Wang Lei", "+86-10-8288-3301", "supply@zgcdigital.example.com", "Beijing", "Beijing", "Room 1508, No. 3 Haidian Street, Haidian District"),
    ("Chengdu Hi-Tech Export Traders Co., Ltd.", "Liu Yang", "+86-28-8533-7710", "export@cdhitech.example.com", "Chengdu", "Sichuan", "No. 66 Tianfu Third Street, High-Tech Zone"),
    ("Hong Kong Kowloon Tech Supply Ltd.", "Chan Ka Ho", "+852-2788-4412", "info@kowloontech-supply.example.com", "Hong Kong", "Hong Kong SAR", "Unit 1103, 18 Cheung Sha Wan Road, Kowloon"),
    ("Wuhan Optics Valley Electronics Co., Ltd.", "Hu Jun", "+86-27-8766-2290", "sales@ov-electronics.example.com", "Wuhan", "Hubei", "No. 199 Luoyu Road, Hongshan District"),
    ("Hangzhou West Lake IT Distribution Co., Ltd.", "Shen Qian", "+86-571-8886-5512", "order@wl-itdist.example.com", "Hangzhou", "Zhejiang", "No. 288 Wenyi Road, Gongshu District"),
    ("Nanjing Zhujiang Road Computer Market Co., Ltd.", "Zhang Hao", "+86-25-8366-9001", "market@zjr-computer.example.com", "Nanjing", "Jiangsu", "No. 333 Zhujiang Road, Xuanwu District"),
    ("Xi'an High-Tech Zone Supply Co., Ltd.", "Zhao Peng", "+86-29-8833-6620", "supply@xianhitech.example.com", "Xi'an", "Shaanxi", "No. 52 Keji Road, Yanta District"),
    ("Tianjin Binhai Import & Export Trading Co., Ltd.", "Sun Li", "+86-22-2566-8807", "trade@tbbin hai.example.com".replace(" ", ""), "Tianjin", "Tianjin", "Room 907, No. 79 Xincheng West Road, Binhai New Area"),
    ("Suzhou Industrial Park Computer Supply Co., Ltd.", "Xu Feng", "+86-512-6288-4413", "sales@sip-computer.example.com", "Suzhou", "Jiangsu", "No. 168 Xinghu Street, Suzhou Industrial Park"),
]

# ---------------------------------------------------------------------------
# product catalogue definition
# ---------------------------------------------------------------------------
# each entry: (brand, model, tier, [cpus], [gpus], [ram], [storage])

MODELS = [
    # ---- Lenovo ----
    ("Lenovo", "ThinkPad E14 Gen 5", "business", ["Intel Core i5-1335U", "Intel Core i7-1355U", "AMD Ryzen 5 7530U"], ["Intel Iris Xe Graphics", "AMD Radeon Graphics"], [16, 32], [512, 1024]),
    ("Lenovo", "ThinkPad T14 Gen 4", "business", ["Intel Core i5-1345U", "Intel Core i7-1365U"], ["Intel Iris Xe Graphics"], [16, 32], [512, 1024]),
    ("Lenovo", "ThinkBook 14+", "mainstream", ["Intel Core i5-13500H", "Intel Core i7-13700H"], ["Intel Iris Xe Graphics"], [16, 32], [512, 1024]),
    ("Lenovo", "IdeaPad Slim 3", "budget", ["Intel Core i3-1315U", "AMD Ryzen 5 7520U"], ["Intel UHD Graphics", "AMD Radeon 610M Graphics"], [8, 16], [256, 512]),
    ("Lenovo", "Legion 5", "gaming", ["AMD Ryzen 7 7840HS", "Intel Core i7-13650HX"], ["NVIDIA GeForce RTX 4060", "NVIDIA GeForce RTX 4050"], [16, 32], [512, 1024]),
    ("Lenovo", "Legion Pro 5", "gaming", ["Intel Core i7-13700HX", "Intel Core i9-13900HX"], ["NVIDIA GeForce RTX 4070", "NVIDIA GeForce RTX 4080"], [32], [1024]),
    ("Lenovo", "Yoga Slim 7", "ultrabook", ["Intel Core i7-1360P", "AMD Ryzen 7 7840U"], ["Intel Iris Xe Graphics", "AMD Radeon 780M Graphics"], [16, 32], [512, 1024]),
    ("Lenovo", "LOQ 15", "gaming", ["Intel Core i5-13420H", "Intel Core i7-13620H"], ["NVIDIA GeForce RTX 4050"], [16], [512, 1024]),

    # ---- ASUS ----
    ("ASUS", "VivoBook 15", "budget", ["Intel Core i5-1335U", "AMD Ryzen 5 7530U"], ["Intel Iris Xe Graphics", "AMD Radeon Graphics"], [8, 16], [512]),
    ("ASUS", "Zenbook 14 OLED", "ultrabook", ["Intel Core i7-1360P", "AMD Ryzen 7 7840U"], ["Intel Iris Xe Graphics"], [16, 32], [1024]),
    ("ASUS", "TUF Gaming A15", "gaming", ["AMD Ryzen 7 7735HS", "AMD Ryzen 9 7940HS"], ["NVIDIA GeForce RTX 4050", "NVIDIA GeForce RTX 4060"], [16, 32], [512, 1024]),
    ("ASUS", "ROG Strix G16", "gaming", ["Intel Core i7-13650HX", "Intel Core i9-13980HX"], ["NVIDIA GeForce RTX 4060", "NVIDIA GeForce RTX 4070"], [16, 32], [1024]),
    ("ASUS", "ROG Zephyrus G14", "gaming", ["AMD Ryzen 9 7940HS"], ["NVIDIA GeForce RTX 4060", "NVIDIA GeForce RTX 4070"], [16, 32], [1024]),
    ("ASUS", "Vivobook Pro 16", "creator", ["Intel Core i7-13700H"], ["NVIDIA GeForce RTX 4060"], [16, 32], [1024]),
    ("ASUS", "ExpertBook B1", "business", ["Intel Core i5-1335U", "Intel Core i7-1355U"], ["Intel Iris Xe Graphics"], [16], [512]),

    # ---- Acer ----
    ("Acer", "Aspire 5", "budget", ["Intel Core i5-1335U", "AMD Ryzen 5 7530U"], ["Intel Iris Xe Graphics", "AMD Radeon Graphics"], [8, 16], [512]),
    ("Acer", "Aspire 7", "mainstream", ["AMD Ryzen 5 7535HS", "AMD Ryzen 7 7735HS"], ["NVIDIA GeForce RTX 2050", "NVIDIA GeForce GTX 1650"], [16], [512]),
    ("Acer", "Nitro V 15", "gaming", ["Intel Core i5-13420H", "Intel Core i7-13620H"], ["NVIDIA GeForce RTX 4050"], [16], [512, 1024]),
    ("Acer", "Predator Helios 16", "gaming", ["Intel Core i7-13700HX", "Intel Core i9-13900HX"], ["NVIDIA GeForce RTX 4070", "NVIDIA GeForce RTX 4080"], [32], [1024]),
    ("Acer", "Swift Go 14", "ultrabook", ["Intel Core i5-13500H", "Intel Core i7-13700H"], ["Intel Iris Xe Graphics"], [16], [512, 1024]),
    ("Acer", "TravelMate P2", "business", ["Intel Core i5-1335U"], ["Intel Iris Xe Graphics"], [16], [512]),
    ("Acer", "Chromebook 314", "budget", ["Intel Celeron N4500"], ["Intel UHD Graphics"], [4, 8], [64, 128]),

    # ---- Dell ----
    ("Dell", "Inspiron 15 3530", "budget", ["Intel Core i5-1335U", "Intel Core i7-1355U"], ["Intel Iris Xe Graphics"], [8, 16], [512]),
    ("Dell", "Latitude 5440", "business", ["Intel Core i5-1345U", "Intel Core i7-1365U"], ["Intel Iris Xe Graphics"], [16], [512]),
    ("Dell", "XPS 13 9340", "ultrabook", ["Intel Core Ultra 7 155H"], ["Intel Arc Graphics"], [16, 32], [512, 1024]),
    ("Dell", "Vostro 3520", "business", ["Intel Core i5-1235U"], ["Intel Iris Xe Graphics"], [8, 16], [512]),
    ("Dell", "G15 5530", "gaming", ["Intel Core i5-13450HX", "Intel Core i7-13650HX"], ["NVIDIA GeForce RTX 4050", "NVIDIA GeForce RTX 4060"], [16], [512, 1024]),
    ("Dell", "Precision 3580", "workstation", ["Intel Core i7-1360P"], ["NVIDIA RTX A500"], [16, 32], [512, 1024]),
    ("Dell", "Alienware m16", "gaming", ["Intel Core i7-13700HX", "Intel Core i9-13900HX"], ["NVIDIA GeForce RTX 4070", "NVIDIA GeForce RTX 4080"], [32], [1024]),

    # ---- HP ----
    ("HP", "Pavilion 15", "budget", ["Intel Core i5-1335U", "AMD Ryzen 5 7530U"], ["Intel Iris Xe Graphics", "AMD Radeon Graphics"], [8, 16], [512]),
    ("HP", "Victus 16", "gaming", ["Intel Core i5-13500H", "Intel Core i7-13700H"], ["NVIDIA GeForce RTX 4050", "NVIDIA GeForce RTX 4060"], [16], [512, 1024]),
    ("HP", "OMEN 16", "gaming", ["Intel Core i7-13700HX", "Intel Core i9-13900HX"], ["NVIDIA GeForce RTX 4060", "NVIDIA GeForce RTX 4070"], [16, 32], [1024]),
    ("HP", "EliteBook 840 G10", "business", ["Intel Core i5-1345U", "Intel Core i7-1365U"], ["Intel Iris Xe Graphics"], [16, 32], [512, 1024]),
    ("HP", "ProBook 450 G10", "business", ["Intel Core i5-1335U"], ["Intel Iris Xe Graphics"], [8, 16], [512]),
    ("HP", "15s", "budget", ["Intel Core i3-1215U", "Intel Core i5-1335U"], ["Intel UHD Graphics", "Intel Iris Xe Graphics"], [8], [256, 512]),
    ("HP", "Spectre x360 14", "ultrabook", ["Intel Core i7-1355U"], ["Intel Iris Xe Graphics"], [16], [512, 1024]),

    # ---- MSI ----
    ("MSI", "Modern 15", "mainstream", ["Intel Core i5-1335U", "Intel Core i7-1355U"], ["Intel Iris Xe Graphics"], [16], [512, 1024]),
    ("MSI", "Thin GF63", "gaming", ["Intel Core i5-12450H", "Intel Core i7-12650H"], ["NVIDIA GeForce RTX 4050"], [16], [512]),
    ("MSI", "Katana 15", "gaming", ["Intel Core i7-13620H"], ["NVIDIA GeForce RTX 4060", "NVIDIA GeForce RTX 4070"], [16], [1024]),
    ("MSI", "Sword 16", "gaming", ["Intel Core i7-13620H"], ["NVIDIA GeForce RTX 4060"], [16, 32], [1024]),
    ("MSI", "Prestige 16 AI Evo", "ultrabook", ["Intel Core Ultra 7 155H"], ["Intel Arc Graphics"], [32], [1024]),
    ("MSI", "Raider GE78", "gaming", ["Intel Core i7-13700HX", "Intel Core i9-13980HX"], ["NVIDIA GeForce RTX 4070", "NVIDIA GeForce RTX 4080"], [32, 64], [1024, 2048]),
    ("MSI", "Cyborg 15", "gaming", ["Intel Core i5-13420H"], ["NVIDIA GeForce RTX 4050"], [16], [512]),
]

# tier -> (min purchase price, max purchase price, warranty months, markup low, markup high)
TIERS = {
    "budget":      (280, 470, 12, 1.10, 1.24),
    "business":    (640, 1050, 36, 1.10, 1.22),
    "mainstream":  (520, 800, 24, 1.12, 1.26),
    "ultrabook":   (880, 1500, 24, 1.12, 1.25),
    "gaming":      (950, 2200, 24, 1.10, 1.24),
    "creator":     (1050, 1450, 24, 1.12, 1.22),
    "workstation": (1350, 1900, 36, 1.10, 1.20),
}

GPU_BY_BRAND = {}

TARGET_PRODUCTS = 150

products = []          # dicts
seen = set()

# build candidate variants deterministically: iterate models round-robin so
# that the 150 products cover all six brands and all 43 models evenly.
random.shuffle(MODELS)

model_variants = {}
for (brand, model, tier, cpus, gpus, rams, storages) in MODELS:
    variants = []
    for cpu in cpus:
        for ram in rams:
            for storage in storages:
                gpu = gpus[0]
                if "AMD Ryzen" in cpu and "AMD" not in gpu and len(gpus) > 1:
                    gpu = gpus[1]
                if "Intel" not in cpu and "Intel" in gpu and len(gpus) > 1:
                    gpu = gpus[1]
                variants.append((cpu, gpu, ram, storage))
    random.shuffle(variants)
    model_variants[(brand, model)] = (tier, variants)

TARGET_NEW = 130
model_keys = list(model_variants.keys())
random.shuffle(model_keys)
pointer = {k: 0 for k in model_keys}


def make_new(key):
    """Add the next unused variant of a model to the catalogue."""
    brand, model = key
    tier, variants = model_variants[key]
    while pointer[key] < len(variants):
        cpu, gpu, ram, storage = variants[pointer[key]]
        pointer[key] += 1
        k = (brand, model, cpu, ram, storage, "New")
        if k in seen:
            continue
        seen.add(k)
        pmin, pmax, months, mlo, mhi = TIERS[tier]
        purchase = round(random.uniform(pmin, pmax), 2)
        selling = round(purchase * random.uniform(mlo, mhi) / 10) * 10 - 1   # e.g. 799.00
        products.append({
            "brand": brand, "model": model, "cpu": cpu, "gpu": gpu,
            "ram": ram, "storage": storage, "condition": "New",
            "purchase": purchase, "selling": selling, "months": months,
        })
        return True
    return False


# round-robin: every model gets its first variant before any model gets a second
while len(products) < TARGET_NEW:
    progressed = False
    for key in model_keys:
        if len(products) >= TARGET_NEW:
            break
        progressed = make_new(key) or progressed
    if not progressed:
        break

# refurbished / used units: 20 additional products (10 each) cloned from
# existing configurations, sold at a lower price with a shorter warranty
base = list(products)
refurb_pool = [x for x in base if x["condition"] == "New"]
random.shuffle(refurb_pool)
# order the pool brand by brand so that every brand receives refurbished units
buckets = {}
for x in refurb_pool:
    buckets.setdefault(x["brand"], []).append(x)
refurb_pool = []
while any(buckets.values()):
    for b in sorted(buckets):
        if buckets[b]:
            refurb_pool.append(buckets[b].pop())
for cond, factor, months in (("Refurbished", 0.78, 6), ("Used", 0.60, 3)):
    added = 0
    for x in refurb_pool:
        if added >= 10:
            break
        k = (x["brand"], x["model"], x["cpu"], x["ram"], x["storage"], cond)
        if k in seen:
            continue
        seen.add(k)
        q_ = dict(x)
        q_["condition"] = cond
        q_["purchase"] = round(x["purchase"] * factor, 2)
        q_["selling"] = round(x["selling"] * factor / 10) * 10 - 1
        q_["months"] = months
        products.append(q_)
        added += 1

# warranty dates: start spread over 2025-01 .. 2026-11
TODAY = date(2026, 12, 18)


def add_months(dt: date, months: int) -> date:
    total = dt.month - 1 + months
    return date(dt.year + total // 12, total % 12 + 1, min(dt.day, 28))


for p in products:
    wstart = rand_date(d("2025-01-05"), d("2026-11-15"))
    p["wstart"], p["wend"] = wstart, add_months(wstart, p["months"])

# a few active warranties are made to expire within the next 30 days so that
# the "Expiring Soon" state of v_warranty_status is represented in the data
active = [p for p in products if p["wend"] > TODAY]
random.shuffle(active)
for p in active[:6]:
    p["wend"] = TODAY + timedelta(days=random.randint(4, 30))
    p["wstart"] = add_months(p["wend"], -p["months"])

# assign product ids in a stable order
products.sort(key=lambda x: (x["brand"], x["model"], x["condition"], x["cpu"], x["ram"], x["storage"]))
for i, p in enumerate(products, start=1):
    p["id"] = i

# ---------------------------------------------------------------------------
# customers
# ---------------------------------------------------------------------------

FIRST_CN = ["Wei", "Fang", "Na", "Jun", "Min", "Lei", "Yan", "Jing", "Hao", "Tao", "Lin", "Xin", "Qiang", "Yu", "Dan", "Peng", "Jie", "Mei", "Bin", "Lan"]
LAST_CN = ["Wang", "Li", "Zhang", "Liu", "Chen", "Yang", "Huang", "Zhao", "Wu", "Zhou", "Xu", "Sun", "Ma", "Zhu", "Hu", "Guo", "He", "Gao", "Lin", "Luo"]
FIRST_INT = ["Ahmed", "Mohamed", "Youssef", "Omar", "Sara", "Fatima", "James", "Emily", "Daniel", "Sofia", "Lina", "Karim", "Nadia", "Ali", "Hassan", "Mariam", "Lucas", "Anna", "Ivan", "Noor"]
LAST_INT = ["Benali", "Mansouri", "Haddad", "Boudiaf", "Zhang", "Smith", "Johnson", "Brown", "Garcia", "Ivanov", "Kumar", "Rahman", "Hosseini", "Sato", "Kim", "Nguyen", "Diallo", "Traore", "Costa", "Silva"]

CITIES = [
    ("Nanjing", "Jiangsu"), ("Shanghai", "Shanghai"), ("Beijing", "Beijing"), ("Guangzhou", "Guangdong"),
    ("Shenzhen", "Guangdong"), ("Hangzhou", "Zhejiang"), ("Chengdu", "Sichuan"), ("Wuhan", "Hubei"),
    ("Xi'an", "Shaanxi"), ("Tianjin", "Tianjin"), ("Suzhou", "Jiangsu"), ("Chongqing", "Chongqing"),
]
STREETS = ["Zhongshan Road", "Renmin Road", "Jiefang Road", "Xuanwu Road", "Zhujiang Road", "Nanjing Road",
           "Huaihai Road", "Chang'an Road", "Wenyi Road", "Keji Road", "Tianfu Road", "Xinghu Street"]

N_CUSTOMERS = 800
customers = []
emails = set()
for i in range(1, N_CUSTOMERS + 1):
    if random.random() < 0.72:
        name = f"{random.choice(LAST_CN)} {random.choice(FIRST_CN)}"
    else:
        name = f"{random.choice(FIRST_INT)} {random.choice(LAST_INT)}"
    ctype = "Corporate" if random.random() < 0.14 else "Individual"
    if ctype == "Corporate":
        name = f"{name} Technology Co., Ltd." if random.random() < 0.5 else f"{name} Trading Co., Ltd."
    city, prov = random.choice(CITIES)
    phone = f"+86-1{random.randint(30, 89)}{random.randint(1000, 9999)}{random.randint(1000, 9999)}"
    email = f"customer{i:04d}@example.com"
    while email in emails:
        email = f"customer{i:04d}_{random.randint(1, 999)}@example.com"
    emails.add(email)
    customers.append({
        "id": i, "name": name, "phone": phone, "email": email,
        "address": f"No. {random.randint(1, 999)} {random.choice(STREETS)}, {random.choice(['Xuanwu', 'Gulou', 'Qinhuai', 'Jianye', 'Pukou', 'Yuhuatai'])} District, {city}, {prov}",
        "city": city, "type": ctype,
        "created": rand_date(d("2024-03-01"), d("2026-11-30")),
    })

# ---------------------------------------------------------------------------
# sales (20 000)
# ---------------------------------------------------------------------------

N_SALES = 20000
# popularity weights: newest models and gaming laptops sell more
weights = []
for _p in products:
    _w = 1.0
    if "gaming" in _p["model"].lower() or "Legion" in _p["model"] or "ROG" in _p["model"] or "Nitro" in _p["model"] or "Victus" in _p["model"]:
        _w = 1.8
    if _p["condition"] != "New":
        _w = 0.55
    weights.append(_w)
# the two products with the highest ids are recent arrivals that have not been
# sold yet, which makes the "products never sold" query return rows
never_sold = {p["id"] for p in products[-2:]}
weighted_products = [p for p, _w in zip(products, weights) if p["id"] not in never_sold
                     for _ in range(int(_w * 10))]

# month weights: growth trend + seasonality (Sep new semester, Nov Singles' Day, Dec)
months = []
y, m = 2025, 1
while (y, m) <= (2026, 11):
    months.append((y, m))
    m += 1
    if m == 13:
        y, m = y + 1, 1
season = {1: 0.85, 2: 0.75, 3: 0.95, 4: 0.9, 5: 0.95, 6: 1.15, 7: 1.0, 8: 1.25, 9: 1.5, 10: 1.05, 11: 1.6, 12: 1.35}
month_weights = []
for i, (yy, mm) in enumerate(months):
    month_weights.append(season[mm] * (1 + 0.025 * i))

# customers can only place an order after their registration date
_cust_sorted = sorted(customers, key=lambda c: c["created"])
_cust_dates = [c["created"] for c in _cust_sorted]
import bisect


LAST_ORDER_DATE = date(2026, 10, 31)   # customers registered later have not ordered yet


def pick_customer(on_date: date) -> int:
    eligible = bisect.bisect_right(_cust_dates, min(on_date, LAST_ORDER_DATE))
    eligible = max(eligible, 1)
    return _cust_sorted[random.randrange(eligible)]["id"]


sales = []
sale_id = 0
for _ in range(N_SALES):
    p = random.choice(weighted_products)
    yy, mm = random.choices(months, weights=month_weights, k=1)[0]
    day = random.randint(1, 28)
    sdate = date(yy, mm, day)
    qty = random.choices([1, 2, 3, 4, 5], weights=[80, 13, 4, 2, 1], k=1)[0]
    price = p["selling"] * random.uniform(0.90, 1.0)
    price = max(round(price, 2), round(p["purchase"] * 1.02, 2))
    sale_id += 1
    sales.append({
        "id": sale_id, "customer": pick_customer(sdate), "product": p["id"],
        "qty": qty, "price": price, "date": sdate,
    })

# December 2026 (until the 15th)
dec_sales_start = len(sales)
for _ in range(int(N_SALES * 0.055)):
    p = random.choice(weighted_products)
    sdate = date(2026, 12, random.randint(1, 15))
    qty = random.choices([1, 2, 3], weights=[85, 12, 3], k=1)[0]
    price = max(round(p["selling"] * random.uniform(0.90, 1.0), 2), round(p["purchase"] * 1.02, 2))
    sale_id += 1
    sales.append({
        "id": sale_id, "customer": pick_customer(sdate), "product": p["id"],
        "qty": qty, "price": price, "date": sdate,
    })

sales.sort(key=lambda s: (s["date"], s["id"]))
for i, s in enumerate(sales, start=1):
    s["id"] = i

# ---------------------------------------------------------------------------
# purchases  (stock replenishment, total quantity = sold + remaining)
# ---------------------------------------------------------------------------

sold_by_product = {}
first_sale_by_product = {}
for s in sales:
    sold_by_product[s["product"]] = sold_by_product.get(s["product"], 0) + s["qty"]
    pid = s["product"]
    if pid not in first_sale_by_product or s["date"] < first_sale_by_product[pid]:
        first_sale_by_product[pid] = s["date"]

# 14 products are deliberately left below their reorder threshold
low_stock_ids = set()
candidates = sorted(products, key=lambda p: -sold_by_product.get(p["id"], 0))
for idx in range(0, len(candidates), 11):
    if len(low_stock_ids) < 14 and sold_by_product.get(candidates[idx]["id"], 0) > 20:
        low_stock_ids.add(candidates[idx]["id"])
for p in products:
    if len(low_stock_ids) < 14 and sold_by_product.get(p["id"], 0) > 20:
        low_stock_ids.add(p["id"])

low_targets = [0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
low_target_map = {}
for i, pid in enumerate(sorted(low_stock_ids)):
    low_target_map[pid] = low_targets[i % len(low_targets)]

purchases = []
purchase_id = 0
product_purchase_price = {}
for p in products:
    sold = sold_by_product.get(p["id"], 0)
    if p["id"] in low_target_map:
        remaining = low_target_map[p["id"]]
        threshold = remaining + random.randint(5, 15)
    else:
        remaining = random.randint(25, 140)
        threshold = max(3, round(sold / 24 * 1.3))
        if threshold >= remaining:
            threshold = max(3, remaining - 1)
    p["remaining"] = remaining
    p["threshold"] = threshold
    total = sold + remaining
    if total == 0:
        total = 20

    lots = random.randint(2, 5)
    # split total over lots, minimum 5 units each
    cuts = sorted(random.sample(range(1, total), lots - 1)) if total > lots * 6 else []
    if not cuts:
        lots, cuts = 1, []
    bounds = [0] + cuts + [total]
    quantities = [bounds[i + 1] - bounds[i] for i in range(len(bounds) - 1)]

    first_sale = first_sale_by_product.get(p["id"], d("2025-06-01"))
    last_date = d("2026-11-30")
    # first lot is ordered before the first sale
    first_lot = max(d("2025-01-03"), first_sale - timedelta(days=random.randint(8, 40)))
    dates = [first_lot]
    for _ in range(lots - 1):
        dates.append(rand_date(first_lot, last_date))
    dates.sort()

    unit_price = round(p["purchase"] * random.uniform(0.95, 1.05), 2)
    for qty, pdate in zip(quantities, dates):
        purchase_id += 1
        purchases.append({
            "id": purchase_id, "supplier": random.randint(1, len(SUPPLIERS)), "product": p["id"],
            "qty": qty, "price": unit_price, "date": pdate,
        })

# ---------------------------------------------------------------------------
# payments
# ---------------------------------------------------------------------------

METHODS_SALE = ["Online Payment", "Credit Card", "Debit Card", "Bank Transfer", "Cash"]
METHOD_WEIGHTS = [38, 25, 15, 14, 8]

payments = []
pay_id = 0
recent_cut = d("2026-11-05")

for s in sales:
    pay_id += 1
    amount = round(s["qty"] * s["price"], 2)
    if s["date"] >= recent_cut:
        status = random.choices(["Paid", "Pending", "Failed"], weights=[62, 35, 3], k=1)[0]
    else:
        status = random.choices(["Paid", "Refunded", "Failed"], weights=[98, 1, 1], k=1)[0]
    pdate = min(s["date"] + timedelta(days=random.randint(0, 3)), d("2026-12-17"))
    payments.append({
        "id": pay_id, "sale": s["id"], "purchase": None, "amount": amount, "date": pdate,
        "method": random.choices(METHODS_SALE, weights=METHOD_WEIGHTS, k=1)[0], "status": status,
    })

for pu in purchases:
    pay_id += 1
    amount = round(pu["qty"] * pu["price"], 2)
    if pu["date"] >= d("2026-11-15"):
        status = random.choices(["Paid", "Pending"], weights=[40, 60], k=1)[0]
    else:
        status = random.choices(["Paid", "Failed"], weights=[99, 1], k=1)[0]
    pdate = min(pu["date"] + timedelta(days=random.randint(0, 5)), d("2026-12-17"))
    payments.append({
        "id": pay_id, "sale": None, "purchase": pu["id"], "amount": amount, "date": pdate,
        "method": random.choices(["Bank Transfer", "Credit Card"], weights=[85, 15], k=1)[0], "status": status,
    })

# ---------------------------------------------------------------------------
# shipments
# ---------------------------------------------------------------------------

COMPANIES = ["SF Express", "JD Logistics", "YTO Express", "ZTO Express", "STO Express", "Deppon Logistics"]
COMPANY_WEIGHTS = [34, 26, 14, 12, 8, 6]
PREFIX = {"SF Express": "SF", "JD Logistics": "JD", "YTO Express": "YT", "ZTO Express": "ZT", "STO Express": "STO", "Deppon Logistics": "DPK"}

shipments = []
used_tracking = set()
track_seq = 10000000
for s in sales:
    company = random.choices(COMPANIES, weights=COMPANY_WEIGHTS, k=1)[0]
    track_seq += random.randint(1, 7)
    ship_date = min(s["date"] + timedelta(days=random.randint(0, 2)), d("2026-12-17"))
    tracking = f"{PREFIX[company]}{ship_date.strftime('%y%m%d')}{track_seq}"
    while tracking in used_tracking:
        track_seq += 1
        tracking = f"{PREFIX[company]}{ship_date.strftime('%y%m%d')}{track_seq}"
    used_tracking.add(tracking)
    if s["date"] <= d("2026-11-20"):
        status = random.choices(["Delivered", "Returned", "In Transit"], weights=[97, 1.5, 1.5], k=1)[0]
        if status == "Delivered":
            ship_date = min(s["date"] + timedelta(days=random.randint(1, 4)), d("2026-12-17"))
    elif s["date"] <= d("2026-12-08"):
        status = random.choices(["In Transit", "Delivered"], weights=[60, 40], k=1)[0]
    else:
        status = random.choices(["Preparing", "In Transit"], weights=[70, 30], k=1)[0]
    shipments.append({
        "sale": s["id"], "company": company, "tracking": tracking, "date": ship_date, "status": status,
    })

# ---------------------------------------------------------------------------
# SQL output
# ---------------------------------------------------------------------------

out = []
w = out.append

w("-- ============================================================================")
w("-- Laptop Inventory and Sales Management System")
w("-- File    : database/sample_data.sql")
w("-- Purpose : Populate laptop_management with a realistic, internally consistent")
w("--           dataset (generated by database/generate_sample_data.py).")
w("-- Content : 12 suppliers, 150 products, 800 customers, %d purchases," % len(purchases))
w("--           %d sales, %d payments and %d shipments." % (len(sales), len(payments), len(shipments)))
w("-- Currency: US dollars")
w("-- Run with: mysql -u <user> -p laptop_management < database/sample_data.sql")
w("-- ============================================================================")
w("")
w("USE laptop_management;")
w("")
w("SET autocommit = 0;")
w("SET unique_checks = 0;")
w("SET foreign_key_checks = 0;")
w("START TRANSACTION;")
w("")


def batch_insert(table, columns, rows, batch_size=500):
    w(f"-- {len(rows)} rows")
    for start in range(0, len(rows), batch_size):
        chunk = rows[start:start + batch_size]
        w(f"INSERT INTO {table} ({', '.join(columns)}) VALUES")
        for i, r in enumerate(chunk):
            w("  (" + r + ")" + ("," if i < len(chunk) - 1 else ";"))
    w("")


# suppliers
rows = []
for i, (name, contact, phone, email, city, prov, addr) in enumerate(SUPPLIERS, start=1):
    rows.append(
        f"{i}, {q(name)}, {q(contact)}, {q(phone)}, {q(email)}, {q(city)}, {q(prov)}, {q(addr)}, '2024-09-01'"
    )
batch_insert("suppliers", ["supplier_id", "supplier_name", "contact_person", "phone", "email", "city", "province", "address", "created_at"], rows)

# products
rows = []
for p in products:
    rows.append(
        f"{p['id']}, {q(p['brand'])}, {q(p['model'])}, {q(p['cpu'])}, {q(p['gpu'])}, {p['ram']}, {p['storage']}, "
        f"{q(p['condition'])}, {money(p['purchase'])}, {money(p['selling'])}, '{p['wstart']}', '{p['wend']}'"
    )
batch_insert("products", ["product_id", "brand", "model", "cpu", "gpu", "ram_gb", "storage_gb", "condition_type", "purchase_price", "selling_price", "warranty_start", "warranty_end"], rows)

# customers
rows = []
for c in customers:
    rows.append(
        f"{c['id']}, {q(c['name'])}, {q(c['phone'])}, {q(c['email'])}, {q(c['address'])}, {q(c['city'])}, {q(c['type'])}, '{c['created']}'"
    )
batch_insert("customers", ["customer_id", "customer_name", "phone", "email", "address", "city", "customer_type", "created_at"], rows)

# purchases
purchases.sort(key=lambda x: (x["date"], x["id"]))
for i, pu in enumerate(purchases, start=1):
    pu["id"] = i
rows = []
for pu in purchases:
    rows.append(
        f"{pu['id']}, {pu['supplier']}, {pu['product']}, {pu['qty']}, '{pu['date']}', {money(pu['price'])}"
    )
batch_insert("purchases", ["purchase_id", "supplier_id", "product_id", "quantity", "purchase_date", "purchase_price"], rows)

# inventory
rows = []
for i, p in enumerate(products, start=1):
    rows.append(f"{i}, {p['id']}, {p['remaining']}, {p['threshold']}, '2026-12-15'")
batch_insert("inventory", ["inventory_id", "product_id", "available_quantity", "min_stock_threshold", "last_updated"], rows)

# sales
rows = []
for s in sales:
    rows.append(
        f"{s['id']}, {s['customer']}, {s['product']}, {s['qty']}, {money(s['price'])}, '{s['date']}'"
    )
batch_insert("sales", ["sale_id", "customer_id", "product_id", "quantity", "selling_price", "sale_date"], rows)

# payments: sale payments ids were assigned before purchase payments; renumber by date
payments.sort(key=lambda x: (x["date"], x["id"]))
rows = []
for i, pay in enumerate(payments, start=1):
    sale_id = "NULL" if pay["sale"] is None else str(pay["sale"])
    purchase_id = "NULL" if pay["purchase"] is None else str(pay["purchase"])
    rows.append(
        f"{i}, {sale_id}, {purchase_id}, {money(pay['amount'])}, '{pay['date']}', {q(pay['method'])}, {q(pay['status'])}"
    )
batch_insert("payments", ["payment_id", "sale_id", "purchase_id", "amount", "payment_date", "payment_method", "payment_status"], rows)

# shipments
rows = []
for i, sh in enumerate(shipments, start=1):
    rows.append(
        f"{i}, {sh['sale']}, {q(sh['company'])}, {q(sh['tracking'])}, '{sh['date']}', {q(sh['status'])}"
    )
batch_insert("shipments", ["shipment_id", "sale_id", "shipping_company", "tracking_number", "shipping_date", "delivery_status"], rows)

w("COMMIT;")
w("SET foreign_key_checks = 1;")
w("SET unique_checks = 1;")
w("SET autocommit = 1;")
w("")
w("-- End of sample_data.sql")

print("\n".join(out))
