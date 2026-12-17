#!/usr/bin/env python3
"""
er_diagram_report.py
--------------------
Draws documentation/ER_diagram_report.png, the simplified ER diagram used in the
course report.  It shows the eight entities with their key attributes (PK / FK)
and the eight relationships so that the figure stays legible at page width; the
complete diagram with every attribute and data type is ER_diagram.png.

Usage: python3 documentation/er_diagram_report.py
"""

from PIL import Image, ImageDraw, ImageFont

W, H = 1600, 1285
INK = "#1a2733"
HEADER = "#1f3b57"
ROW_ALT = "#f2f6fa"
BORDER = "#4a6b85"
REL = "#2f5f96"
MUTED = "#56697a"

FD = "/usr/share/fonts/truetype/dejavu/"
F_HDR = ImageFont.truetype(FD + "DejaVuSans-Bold.ttf", 30)
F_BODY = ImageFont.truetype(FD + "DejaVuSans.ttf", 25)
F_BOLD = ImageFont.truetype(FD + "DejaVuSans-Bold.ttf", 25)
F_TAG = ImageFont.truetype(FD + "DejaVuSans-Bold.ttf", 17)
F_TITLE = ImageFont.truetype(FD + "DejaVuSans-Bold.ttf", 34)
F_SUB = ImageFont.truetype(FD + "DejaVuSans.ttf", 21)
F_REL = ImageFont.truetype(FD + "DejaVuSans-Bold.ttf", 23)
F_NOTE = ImageFont.truetype(FD + "DejaVuSans.ttf", 16)

HEADER_H = 46
ROW_H = 38

ENTITIES = {
    "suppliers": dict(x=30, y=150, w=330, cols=[
        ("supplier_id", "PK"), ("supplier_name", "UQ"), ("phone", ""), ("email", ""), ("city", "")]),
    "purchases": dict(x=410, y=150, w=350, cols=[
        ("purchase_id", "PK"), ("supplier_id", "FK"), ("product_id", "FK"), ("quantity", ""), ("purchase_price", "")]),
    "payments": dict(x=810, y=150, w=360, cols=[
        ("payment_id", "PK"), ("sale_id", "FK"), ("purchase_id", "FK"), ("amount", ""), ("payment_status", "")]),
    "sales": dict(x=1220, y=150, w=350, cols=[
        ("sale_id", "PK"), ("customer_id", "FK"), ("product_id", "FK"), ("quantity", ""), ("selling_price", "")]),
    "inventory": dict(x=30, y=720, w=330, cols=[
        ("inventory_id", "PK"), ("product_id", "FK"), ("available_quantity", ""), ("min_stock_threshold", "")]),
    "products": dict(x=410, y=690, w=380, cols=[
        ("product_id", "PK"), ("brand", ""), ("model", ""), ("condition_type", ""),
        ("purchase_price", ""), ("selling_price", ""), ("warranty_end", "")]),
    "customers": dict(x=810, y=720, w=360, cols=[
        ("customer_id", "PK"), ("customer_name", ""), ("phone", ""), ("city", ""), ("customer_type", "")]),
    "shipments": dict(x=1220, y=720, w=350, cols=[
        ("shipment_id", "PK"), ("sale_id", "FK"), ("tracking_number", "UQ"),
        ("shipping_date", ""), ("delivery_status", "")]),
}

for _k, _e in ENTITIES.items():
    _e["name"] = _k
    _e["h"] = HEADER_H + len(_e["cols"]) * ROW_H + 8

img = Image.new("RGB", (W, H), "#ffffff")
dr = ImageDraw.Draw(img)


def tw(text, font):
    b = dr.textbbox((0, 0), text, font=font)
    return b[2] - b[0]


def draw_entity(e):
    x, y, w, h = e["x"], e["y"], e["w"], e["h"]
    dr.rounded_rectangle((x + 5, y + 5, x + w + 5, y + h + 5), radius=10, fill="#dde5ec")
    dr.rounded_rectangle((x, y, x + w, y + h), radius=10, fill="#ffffff", outline=BORDER, width=2)
    dr.rounded_rectangle((x, y, x + w, y + HEADER_H), radius=10, fill=HEADER)
    dr.rectangle((x, y + HEADER_H - 12, x + w, y + HEADER_H), fill=HEADER)
    dr.text((x + 14, y + 9), e["name"], font=F_HDR, fill="#ffffff")
    for i, (col, tag) in enumerate(e["cols"]):
        ry = y + HEADER_H + i * ROW_H
        if i % 2 == 1:
            dr.rectangle((x + 2, ry, x + w - 2, ry + ROW_H), fill=ROW_ALT)
        tx = x + 12
        if tag:
            colr = {"PK": "#1f6f43", "FK": "#9c4a1a", "UQ": "#5b5b9c"}[tag]
            dr.text((tx, ry + 11), tag, font=F_TAG, fill=colr)
            tx += tw(tag, F_TAG) + 8
        dr.text((tx, ry + 6), col, font=F_BOLD if tag == "PK" else F_BODY, fill=INK)
    dr.rounded_rectangle((x, y, x + w, y + h), radius=10, outline=BORDER, width=2)


def crow(px, py, side, size=22):
    if side == "left":
        for dy in (-14, 0, 14):
            dr.line((px, py, px - size, py + dy), fill=REL, width=3)
    elif side == "right":
        for dy in (-14, 0, 14):
            dr.line((px, py, px + size, py + dy), fill=REL, width=3)
    elif side == "top":
        for dx in (-14, 0, 14):
            dr.line((px, py, px + dx, py - size), fill=REL, width=3)
    elif side == "bottom":
        for dx in (-14, 0, 14):
            dr.line((px, py, px + dx, py + size), fill=REL, width=3)


def one(px, py, side, gap=10, ln=18):
    if side == "left":
        dr.line((px - gap - ln, py, px - gap, py), fill=REL, width=3)
        dr.line((px - gap - ln, py - 13, px - gap - ln, py + 13), fill=REL, width=3)
    elif side == "right":
        dr.line((px + gap, py, px + gap + ln, py), fill=REL, width=3)
        dr.line((px + gap + ln, py - 13, px + gap + ln, py + 13), fill=REL, width=3)
    elif side == "top":
        dr.line((px, py - gap, px, py - gap - ln), fill=REL, width=3)
        dr.line((px - 13, py - gap - ln, px + 13, py - gap - ln), fill=REL, width=3)
    elif side == "bottom":
        dr.line((px, py + gap, px, py + gap + ln), fill=REL, width=3)
        dr.line((px - 13, py + gap + ln, px + 13, py + gap + ln), fill=REL, width=3)


def label(cx, cy, text):
    w = tw(text, F_REL)
    dr.rounded_rectangle((cx - w // 2 - 7, cy - 3, cx + w // 2 + 7, cy + 24), radius=5, fill="#ffffff")
    dr.text((cx - w // 2, cy), text, font=F_REL, fill=REL)


def mid_row(e, idx=0):
    return e["y"] + HEADER_H + idx * ROW_H + ROW_H // 2


for e in ENTITIES.values():
    draw_entity(e)

E = ENTITIES

# 1 suppliers (1) -> purchases (N)
y = mid_row(E["suppliers"], 0)
dr.line((E["suppliers"]["x"] + E["suppliers"]["w"], y, E["purchases"]["x"], y), fill=REL, width=3)
one(E["suppliers"]["x"] + E["suppliers"]["w"], y, "right")
crow(E["purchases"]["x"], y, "left")
label((E["suppliers"]["x"] + E["suppliers"]["w"] + E["purchases"]["x"]) // 2, 104, "supplies")

# 2 products (1) -> purchases (N), vertical
x = E["purchases"]["x"] + 150
y1 = E["purchases"]["y"] + E["purchases"]["h"]
y2 = E["products"]["y"]
dr.line((x, y2, x, y1), fill=REL, width=3)
one(x, y2, "top")
crow(x, y1, "bottom")
label(x + 78, (y1 + y2) // 2 - 12, "is purchased in")

# 3 purchases (1) -> payments (N)
y = mid_row(E["purchases"], 2)
dr.line((E["purchases"]["x"] + E["purchases"]["w"], y, E["payments"]["x"], y), fill=REL, width=3)
one(E["purchases"]["x"] + E["purchases"]["w"], y, "right")
crow(E["payments"]["x"], y, "left")
label((E["purchases"]["x"] + E["purchases"]["w"] + E["payments"]["x"]) // 2, y - 40, "pays")

# 4 sales (1) -> payments (N)
y = mid_row(E["payments"], 1)
dr.line((E["payments"]["x"] + E["payments"]["w"], y, E["sales"]["x"], y), fill=REL, width=3)
one(E["sales"]["x"], y, "left")
crow(E["payments"]["x"] + E["payments"]["w"], y, "right")
label((E["payments"]["x"] + E["payments"]["w"] + E["sales"]["x"]) // 2, y + 16, "pays")

# 5 products (1) -> inventory (1)
y = mid_row(E["inventory"], 1)
dr.line((E["inventory"]["x"] + E["inventory"]["w"], y, E["products"]["x"], y), fill=REL, width=3)
one(E["inventory"]["x"] + E["inventory"]["w"], y, "right")
one(E["products"]["x"], y, "left")
label((E["inventory"]["x"] + E["inventory"]["w"] + E["products"]["x"]) // 2, y - 46, "1 : 1")

# 6 products (1) -> sales (N), diagonal
p1 = (E["products"]["x"] + E["products"]["w"], E["products"]["y"] + 24)
p2 = (E["sales"]["x"] + 40, E["sales"]["y"] + E["sales"]["h"])
dr.line((p1[0], p1[1], p2[0], p2[1]), fill=REL, width=3)
one(p1[0], p1[1], "right")
crow(p2[0], p2[1], "bottom")
label(950, 520, "is sold in")

# 7 customers (1) -> sales (N), diagonal
p1 = (E["customers"]["x"] + 230, E["customers"]["y"])
p2 = (E["sales"]["x"] + 130, E["sales"]["y"] + E["sales"]["h"])
dr.line((p1[0], p1[1], p2[0], p2[1]), fill=REL, width=3)
one(p1[0], p1[1], "top")
crow(p2[0], p2[1], "bottom")
label(1330, 470, "places")

# 8 sales (1) -> shipments (N), vertical
x = E["sales"]["x"] + 230
dr.line((x, E["sales"]["y"] + E["sales"]["h"], x, E["shipments"]["y"]), fill=REL, width=3)
one(x, E["sales"]["y"] + E["sales"]["h"], "bottom")
crow(x, E["shipments"]["y"], "top")
label(x - 110, 560, "is shipped in")

# legend -------------------------------------------------------------------
lx, ly, lw, lh = 30, 1045, 500, 190
dr.rounded_rectangle((lx, ly, lx + lw, ly + lh), radius=10, fill="#f7fafc", outline="#b8c7d4", width=2)
dr.text((lx + 18, ly + 12), "Legend", font=F_HDR, fill=HEADER)
ly2 = ly + 64
for tag, desc, colr in (("PK", "primary key", "#1f6f43"),
                        ("FK", "foreign key", "#9c4a1a"),
                        ("UQ", "unique key", "#5b5b9c")):
    dr.text((lx + 22, ly2), tag, font=F_TAG, fill=colr)
    dr.text((lx + 84, ly2 - 6), desc, font=F_BODY, fill=INK)
    ly2 += 36
dr.line((lx + 300, ly + 82, lx + 366, ly + 82), fill=REL, width=3)
dr.line((lx + 366, ly + 68, lx + 366, ly + 96), fill=REL, width=3)
dr.text((lx + 380, ly + 70), "one", font=F_BODY, fill=INK)
crow(lx + 330, ly + 128, "right", size=18)
dr.text((lx + 380, ly + 116), "many", font=F_BODY, fill=INK)

dr.text((30, H - 42), "Inventory is 1:1 with products.  payments references exactly one of sales or purchases (CHECK constraint).",
        font=F_NOTE, fill=MUTED)
dr.text((30, H - 20), "Complete diagram with all attributes and data types: documentation/ER_diagram.png",
        font=F_NOTE, fill=MUTED)

dr.text((30, 26), "Laptop Inventory and Sales Management System \u2013 ER diagram",
        font=F_TITLE, fill=HEADER)
dr.text((30, 70), "8 entities and 8 relationships; key attributes shown; full attribute list in the schema",
        font=F_SUB, fill=MUTED)

img.save("documentation/ER_diagram_report.png", "PNG", optimize=True)
print("wrote documentation/ER_diagram_report.png", img.size)
