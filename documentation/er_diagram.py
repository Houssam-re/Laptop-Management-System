#!/usr/bin/env python3
"""
er_diagram.py
-------------
Draws documentation/ER_diagram.png (crow's-foot notation) for the
Laptop Inventory and Sales Management System.

Usage:  python3 documentation/er_diagram.py
Requires: Pillow
"""

from PIL import Image, ImageDraw, ImageFont

W, H = 2400, 1760
BG = "#ffffff"
INK = "#1a2733"
HEADER = "#1f3b57"
HEADER_TEXT = "#ffffff"
ROW_ALT = "#f2f6fa"
BORDER = "#4a6b85"
REL = "#3b6ea5"
MUTED = "#5b6b7a"

FONT_DIR = "/usr/share/fonts/truetype/dejavu/"
F_BOLD = ImageFont.truetype(FONT_DIR + "DejaVuSans-Bold.ttf", 21)
F_BODY = ImageFont.truetype(FONT_DIR + "DejaVuSans.ttf", 17)
F_TYPE = ImageFont.truetype(FONT_DIR + "DejaVuSans.ttf", 14)
F_SMALL = ImageFont.truetype(FONT_DIR + "DejaVuSans-Bold.ttf", 12)
F_TITLE = ImageFont.truetype(FONT_DIR + "DejaVuSans-Bold.ttf", 34)
F_SUB = ImageFont.truetype(FONT_DIR + "DejaVuSans.ttf", 18)
F_REL = ImageFont.truetype(FONT_DIR + "DejaVuSans-Bold.ttf", 17)

# ---------------------------------------------------------------------------
# entity definitions: (key, title, x, y, width, [(name, type, tag)])
#   tag: PK, FK, UQ, ""
# ---------------------------------------------------------------------------

ENTITIES = {
    "suppliers": dict(title="suppliers", x=50, y=140, w=350, cols=[
        ("supplier_id", "INT UNSIGNED", "PK"),
        ("supplier_name", "VARCHAR(100)", "UQ"),
        ("contact_person", "VARCHAR(80)", ""),
        ("phone", "VARCHAR(20)", ""),
        ("email", "VARCHAR(100)", "UQ"),
        ("city, province", "VARCHAR(60)", ""),
        ("address", "VARCHAR(255)", ""),
        ("created_at", "DATE", ""),
    ]),
    "purchases": dict(title="purchases", x=460, y=140, w=350, cols=[
        ("purchase_id", "INT UNSIGNED", "PK"),
        ("supplier_id", "INT UNSIGNED", "FK"),
        ("product_id", "SMALLINT", "FK"),
        ("quantity", "SMALLINT UNSIGNED", ""),
        ("purchase_date", "DATE", ""),
        ("purchase_price", "DECIMAL(10,2)", ""),
    ]),
    "payments": dict(title="payments", x=900, y=140, w=390, cols=[
        ("payment_id", "INT UNSIGNED", "PK"),
        ("sale_id", "INT UNSIGNED NULL", "FK"),
        ("purchase_id", "INT UNSIGNED NULL", "FK"),
        ("amount", "DECIMAL(12,2)", ""),
        ("payment_date", "DATE", ""),
        ("payment_method", "ENUM(...)", ""),
        ("payment_status", "ENUM(...)", ""),
    ]),
    "sales": dict(title="sales", x=1370, y=140, w=360, cols=[
        ("sale_id", "INT UNSIGNED", "PK"),
        ("customer_id", "INT UNSIGNED", "FK"),
        ("product_id", "SMALLINT", "FK"),
        ("quantity", "SMALLINT UNSIGNED", ""),
        ("selling_price", "DECIMAL(10,2)", ""),
        ("sale_date", "DATE", ""),
    ]),
    "shipments": dict(title="shipments", x=1820, y=140, w=340, cols=[
        ("shipment_id", "INT UNSIGNED", "PK"),
        ("sale_id", "INT UNSIGNED", "FK"),
        ("shipping_company", "VARCHAR(60)", ""),
        ("tracking_number", "VARCHAR(40)", "UQ"),
        ("shipping_date", "DATE", ""),
        ("delivery_status", "ENUM(...)", ""),
    ]),
    "inventory": dict(title="inventory", x=50, y=780, w=350, cols=[
        ("inventory_id", "INT UNSIGNED", "PK"),
        ("product_id", "SMALLINT", "FK/UQ"),
        ("available_quantity", "INT UNSIGNED", ""),
        ("min_stock_threshold", "INT UNSIGNED", ""),
        ("last_updated", "DATE", ""),
    ]),
    "products": dict(title="products", x=460, y=700, w=390, cols=[
        ("product_id", "SMALLINT UNSIGNED", "PK"),
        ("brand", "VARCHAR(40)", "UQ*"),
        ("model", "VARCHAR(80)", "UQ*"),
        ("cpu", "VARCHAR(80)", "UQ*"),
        ("gpu", "VARCHAR(80)", ""),
        ("ram_gb", "TINYINT UNSIGNED", "UQ*"),
        ("storage_gb", "SMALLINT UNSIGNED", "UQ*"),
        ("condition_type", "ENUM(...)", "UQ*"),
        ("purchase_price", "DECIMAL(10,2)", ""),
        ("selling_price", "DECIMAL(10,2)", ""),
        ("warranty_start", "DATE", ""),
        ("warranty_end", "DATE", ""),
    ]),
    "customers": dict(title="customers", x=1370, y=700, w=360, cols=[
        ("customer_id", "INT UNSIGNED", "PK"),
        ("customer_name", "VARCHAR(100)", ""),
        ("phone", "VARCHAR(20)", ""),
        ("email", "VARCHAR(100)", "UQ"),
        ("address", "VARCHAR(255)", ""),
        ("city", "VARCHAR(60)", ""),
        ("customer_type", "ENUM(...)", ""),
        ("created_at", "DATE", ""),
    ]),
}

HEADER_H = 42
ROW_H = 30
PAD_BOTTOM = 10

for e in ENTITIES.values():
    e["h"] = HEADER_H + len(e["cols"]) * ROW_H + PAD_BOTTOM


img = Image.new("RGB", (W, H), BG)
dr = ImageDraw.Draw(img)


def text_w(txt, font):
    b = dr.textbbox((0, 0), txt, font=font)
    return b[2] - b[0]


def rounded(box, r, fill, outline, width=2):
    x0, y0, x1, y1 = box
    dr.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def shadow(box, r=12, off=6):
    x0, y0, x1, y1 = box
    dr.rounded_rectangle((x0 + off, y0 + off, x1 + off, y1 + off), radius=r,
                         fill="#dfe6ec")


def draw_entity(e):
    x, y, w, h = e["x"], e["y"], e["w"], e["h"]
    shadow((x, y, x + w, y + h))
    rounded((x, y, x + w, y + h), 10, "#ffffff", BORDER, 2)
    # header
    dr.rounded_rectangle((x, y, x + w, y + HEADER_H), radius=10, fill=HEADER)
    dr.rectangle((x, y + HEADER_H - 10, x + w, y + HEADER_H), fill=HEADER)
    dr.text((x + 14, y + 9), e["title"], font=F_BOLD, fill=HEADER_TEXT)
    # rows
    for i, (name, typ, tag) in enumerate(e["cols"]):
        ry = y + HEADER_H + i * ROW_H
        if i % 2 == 1:
            dr.rectangle((x + 2, ry, x + w - 2, ry + ROW_H), fill=ROW_ALT)
        col = INK if "PK" in tag else "#24323f"
        fname = F_BOLD if "PK" in tag else F_BODY
        tx = x + 12
        if tag:
            tag_col = {"PK": "#1f6f43", "FK": "#9c4a1a", "FK/UQ": "#9c4a1a",
                       "UQ": "#5b5b9c", "UQ*": "#5b5b9c"}[tag]
            dr.text((x + 8, ry + 8), tag if len(tag) <= 2 else tag[:2], font=F_SMALL, fill=tag_col)
            dr.text((x + 8, ry + 8), tag, font=F_SMALL, fill=tag_col) if False else None
            tx = x + 12 + max(24, text_w(tag, F_SMALL) + 8)
        dr.text((tx, ry + 6), name, font=fname, fill=col)
        tw = text_w(name, fname)
        if tx + tw + 6 + text_w(typ, F_TYPE) <= x + w - 8:
            dr.text((x + w - 10 - text_w(typ, F_TYPE), ry + 9), typ, font=F_TYPE, fill=MUTED)
        else:
            dr.text((tx + tw + 22, ry + 9), typ, font=F_TYPE, fill=MUTED)
    dr.rounded_rectangle((x, y, x + w, y + h), radius=10, outline=BORDER, width=2)


def crow_foot(px, py, direction, size=18):
    """draw the 'many' crow's foot at (px,py); direction is the side of the entity"""
    if direction == "left":      # entity is to the left -> foot opens to the left
        dr.line((px, py, px - size, py - 12), fill=REL, width=3)
        dr.line((px, py, px - size, py), fill=REL, width=3)
        dr.line((px, py, px - size, py + 12), fill=REL, width=3)
    elif direction == "right":
        dr.line((px, py, px + size, py - 12), fill=REL, width=3)
        dr.line((px, py, px + size, py), fill=REL, width=3)
        dr.line((px, py, px + size, py + 12), fill=REL, width=3)
    elif direction == "top":
        dr.line((px, py, px - 12, py - size), fill=REL, width=3)
        dr.line((px, py, px, py - size), fill=REL, width=3)
        dr.line((px, py, px + 12, py - size), fill=REL, width=3)
    elif direction == "bottom":
        dr.line((px, py, px - 12, py + size), fill=REL, width=3)
        dr.line((px, py, px, py + size), fill=REL, width=3)
        dr.line((px, py, px + 12, py + size), fill=REL, width=3)


def one_bar(px, py, direction, gap=9, length=16):
    """draw the 'one' bar close to the entity"""
    if direction == "left":
        dr.line((px - gap - length, py, px - gap, py), fill=REL, width=3)
        dr.line((px - gap - length, py - 11, px - gap - length, py + 11), fill=REL, width=3)
    elif direction == "right":
        dr.line((px + gap, py, px + gap + length, py), fill=REL, width=3)
        dr.line((px + gap + length, py - 11, px + gap + length, py + 11), fill=REL, width=3)
    elif direction == "top":
        dr.line((px, py - gap, px, py - gap - length), fill=REL, width=3)
        dr.line((px - 11, py - gap - length, px + 11, py - gap - length), fill=REL, width=3)
    elif direction == "bottom":
        dr.line((px, py + gap, px, py + gap + length), fill=REL, width=3)
        dr.line((px - 11, py + gap + length, px + 11, py + gap + length), fill=REL, width=3)


def rel_label(x, y, label, anchor="la"):
    tw = text_w(label, F_REL)
    dr.rounded_rectangle((x - 6, y - 4, x + tw + 6, y + 22), radius=5, fill="#ffffff")
    dr.text((x, y), label, font=F_REL, fill=REL)


def rel_label_c(cx, cy, label):
    """relationship label centred on (cx, cy)"""
    tw = text_w(label, F_REL)
    dr.rounded_rectangle((cx - tw // 2 - 7, cy - 4, cx + tw // 2 + 7, cy + 21),
                         radius=5, fill="#ffffff")
    dr.text((cx - tw // 2, cy), label, font=F_REL, fill=REL)


def draw_relations():
    E = ENTITIES

    def edge(a, sa, b, sb):
        """anchor point on entity a side sa to entity b side sb"""
        ea, eb = E[a], E[b]
        pts = {
            "left": lambda e: (e["x"], e["y"] + HEADER_H + ROW_H),
            "right": lambda e: (e["x"] + e["w"], e["y"] + HEADER_H + ROW_H),
            "top": lambda e: (e["x"] + e["w"] // 2, e["y"]),
            "bottom": lambda e: (e["x"] + e["w"] // 2, e["y"] + e["h"]),
        }
        return pts[sa](ea), pts[sb](eb)

    # 1. suppliers (1) --- (N) purchases
    (x1, y1), (x2, y2) = edge("suppliers", "right", "purchases", "left")
    dr.line((x1, y1, x2, y2), fill=REL, width=3)
    one_bar(x1, y1, "right")
    crow_foot(x2, y2, "left")
    rel_label_c((x1 + x2) // 2, 113, "supplies")

    # 2. products (1) --- (N) purchases  (vertical)
    x = 700
    y_top = E["purchases"]["y"] + E["purchases"]["h"]
    y_bot = E["products"]["y"]
    dr.line((x, y_bot, x, y_top), fill=REL, width=3)
    one_bar(x, y_bot, "top")
    crow_foot(x, y_top, "bottom")
    rel_label(x + 16, (y_top + y_bot) // 2 - 12, "is purchased in")

    # 3. products (1) --- (1) inventory
    (x1, y1), (x2, y2) = edge("products", "left", "inventory", "right")
    dr.line((x1, y1, x2, y2), fill=REL, width=3)
    one_bar(x1, y1, "left")
    one_bar(x2, y2, "right")
    rel_label_c((x1 + x2) // 2, 660, "is stocked as")

    # 4. products (1) --- (N) sales (diagonal)
    p1 = (E["products"]["x"] + E["products"]["w"], E["products"]["y"] + 40)
    p2 = (E["sales"]["x"] + 60, E["sales"]["y"] + E["sales"]["h"])
    dr.line((p1[0], p1[1], p2[0], p2[1]), fill=REL, width=3)
    one_bar(p1[0], p1[1], "right")
    crow_foot(p2[0], p2[1], "bottom")
    rel_label_c(1140, 520, "is sold in")

    # 5. customers (1) --- (N) sales
    x = E["customers"]["x"] + E["customers"]["w"] // 2
    y_top = E["sales"]["y"] + E["sales"]["h"]
    y_bot = E["customers"]["y"]
    dr.line((x, y_bot, x, y_top), fill=REL, width=3)
    one_bar(x, y_bot, "top")
    crow_foot(x, y_top, "bottom")
    rel_label(x + 16, (y_top + y_bot) // 2 - 12, "places")

    # 6. sales (1) --- (N) payments : payments.sale_id
    y = E["payments"]["y"] + HEADER_H + 1 * ROW_H + ROW_H // 2
    x_left = E["payments"]["x"] + E["payments"]["w"]
    x_right = E["sales"]["x"]
    dr.line((x_left, y, x_right, y), fill=REL, width=3)
    one_bar(x_right, y, "left")
    crow_foot(x_left, y, "right")
    rel_label_c((x_left + x_right) // 2, y + 14, "pays")

    # 7. purchases (1) --- (N) payments : payments.purchase_id
    y = E["payments"]["y"] + HEADER_H + 2 * ROW_H + ROW_H // 2
    x_left = E["purchases"]["x"] + E["purchases"]["w"]
    x_right = E["payments"]["x"]
    dr.line((x_left, y, x_right, y), fill=REL, width=3)
    one_bar(x_left, y, "left")
    crow_foot(x_right, y, "right")
    rel_label_c((x_left + x_right) // 2, y - 40, "pays")

    # 8. sales (1) --- (N) shipments
    (x1, y1), (x2, y2) = edge("sales", "right", "shipments", "left")
    dr.line((x1, y1, x2, y2), fill=REL, width=3)
    one_bar(x1, y1, "left")
    crow_foot(x2, y2, "left")
    rel_label_c((x1 + x2) // 2, 113, "is shipped in")


def draw_legend():
    x, y = 900, 1090
    w, h = 480, 210
    rounded((x, y, x + w, y + h), 10, "#f7fafc", "#b8c7d4", 2)
    dr.text((x + 18, y + 14), "Legend", font=F_BOLD, fill=HEADER)
    lines = [
        ("PK", "primary key", "#1f6f43"),
        ("FK", "foreign key", "#9c4a1a"),
        ("UQ", "unique key (UQ* = part of a composite unique key)", "#5b5b9c"),
    ]
    ly = y + 50
    for tag, desc, col in lines:
        dr.text((x + 18, ly), tag, font=F_SMALL, fill=col)
        dr.text((x + 70, ly - 3), desc, font=F_BODY, fill=INK)
        ly += 30
    dr.line((x + 18, ly + 10, x + 78, ly + 10), fill=REL, width=3)
    dr.text((x + 90, ly - 2), "one  (mandatory parent row)", font=F_BODY, fill=INK)
    ly += 34
    px = x + 18
    crow_foot(px + 20, ly + 8, "right", size=14)
    dr.text((x + 90, ly - 2), "many  (zero or more child rows)", font=F_BODY, fill=INK)
    dr.text((x + 18, ly + 40), "payments references exactly one of sales or purchases", font=F_TYPE, fill=MUTED)
    dr.text((x + 18, ly + 58), "(enforced by CHECK chk_payments_reference)", font=F_TYPE, fill=MUTED)


# ---------------------------------------------------------------------------

dr.text((50, 30), "Laptop Inventory and Sales Management System - Entity-Relationship Diagram",
        font=F_TITLE, fill=HEADER)
dr.text((50, 78), "Crow's-foot notation  |  MySQL 8.0 / InnoDB  |  8 entities, 8 relationships",
        font=F_SUB, fill=MUTED)

for e in ENTITIES.values():
    draw_entity(e)

draw_relations()
draw_legend()

# footnote about the assumptions
note = ("Assumptions: one product line per purchase and per sale (a purchase lot or a sales order is represented by a single row); "
        "inventory is 1:1 with products; a sale is paid by at least one payment record and shipped by at least one shipment record.")
dr.text((50, H - 70), note, font=F_TYPE, fill=MUTED)
dr.text((50, H - 48), "Generated by documentation/er_diagram.py", font=F_TYPE, fill=MUTED)

out = "documentation/ER_diagram.png"
img.save(out, "PNG", optimize=True)
print("wrote", out, img.size)
