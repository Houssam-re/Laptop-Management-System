#!/usr/bin/env python3
"""
build_report.py
---------------
Builds report/course_report.docx (and, with LibreOffice, course_report.pdf).

The document follows the report template of the Database Fundamentals & Systems
course: Times New Roman, 1.25 line spacing, centred bold title, three heading
levels, abstract of 150-300 words, 3-5 keywords, numbered sections, references.

Usage:
    python3 report/build_report.py [--toc toc_pages.json]

If --toc is given, the JSON file maps heading -> printed page number and is used
to fill the table of contents.  The page numbers are produced by build_report.py
--scan-pdf after a first PDF render (see report/README in the repository).
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

FONT = "Times New Roman"
OUTLINE_PAGES = None   # filled from --toc


# ---------------------------------------------------------------------------
# low level helpers
# ---------------------------------------------------------------------------

def _set_run(run, size=12, bold=False, italic=False, name=FONT, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color:
        run.font.color.rgb = RGBColor(*color)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    rfonts.set(qn("w:eastAsia"), name)
    rfonts.set(qn("w:cs"), name)


def _shade(paragraph, fill="F2F2F2"):
    ppr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.append(shd)


def _box(paragraph):
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "6")
        el.set(qn("w:space"), "2")
        el.set(qn("w:color"), "BFBFBF")
        pbdr.append(el)
    ppr.append(pbdr)


def _page_number_footer(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(fld_end)
    _set_run(run, 10.5)


def _page_number_start(section, start=1):
    sect_pr = section._sectPr
    pg = sect_pr.find(qn("w:pgNumType"))
    if pg is None:
        pg = OxmlElement("w:pgNumType")
        sect_pr.append(pg)
    pg.set(qn("w:start"), str(start))


def _table_borders(table):
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "808080")
        borders.append(el)
    tbl_pr.append(borders)


# ---------------------------------------------------------------------------
# block writers
# ---------------------------------------------------------------------------

def add_heading(doc, text, level):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(14 if level == 1 else (10 if level == 2 else 8))
    pf.space_after = Pt(6)
    pf.line_spacing = 1.25
    pf.keep_with_next = True
    pf.first_line_indent = Cm(0)
    size = {1: 16, 2: 14, 3: 12}[level]
    run = p.add_run(text)
    _set_run(run, size=size, bold=True)
    # outline level so that Word can build a TOC if the user wants one
    ppr = p._p.get_or_add_pPr()
    ol = OxmlElement("w:outlineLvl")
    ol.set(qn("w:val"), str(level - 1))
    ppr.append(ol)
    return p


def add_body(doc, text, indent=True, size=12, space_after=6, align="justify"):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.25
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.first_line_indent = Cm(0.74) if indent else Cm(0)
    pf.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
                    "left": WD_ALIGN_PARAGRAPH.LEFT,
                    "center": WD_ALIGN_PARAGRAPH.CENTER}[align]
    run = p.add_run(text)
    _set_run(run, size=size)
    return p


def add_shaded(doc, label, text, size=11):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.25
    pf.space_after = Pt(6)
    pf.first_line_indent = Cm(0)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r1 = p.add_run(label)
    _set_run(r1, size=size, bold=True)
    r2 = p.add_run(text)
    _set_run(r2, size=size)
    return p


def add_code(doc, code):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.0
    pf.space_before = Pt(2)
    pf.space_after = Pt(8)
    pf.left_indent = Cm(0.4)
    pf.first_line_indent = Cm(0)
    pf.keep_together = True
    _shade(p, "F5F5F5")
    _box(p)
    lines = code.strip("\n").split("\n")
    for i, line in enumerate(lines):
        run = p.add_run(line)
        _set_run(run, size=9, name="Consolas")
        if i < len(lines) - 1:
            run.add_break()
    return p


def add_caption(doc, text, keep_with_next=True):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf.space_before = Pt(6)
    pf.space_after = Pt(4)
    pf.line_spacing = 1.25
    pf.first_line_indent = Cm(0)
    pf.keep_with_next = keep_with_next
    run = p.add_run(text)
    _set_run(run, size=10.5, bold=True)
    return p


def add_table(doc, caption, headers, rows, widths=None, font_size=10):
    add_caption(doc, caption)
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _table_borders(table)
    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        _set_run(p.add_run(h), size=font_size, bold=True)
        tcpr = hdr[i]._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), "E8EDF2")
        tcpr.append(shd)
    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            p.alignment = (WD_ALIGN_PARAGRAPH.LEFT
                           if (i == 0 or len(str(val)) > 24)
                           else WD_ALIGN_PARAGRAPH.CENTER)
            _set_run(p.add_run(str(val)), size=font_size)
    if widths:
        for row in table.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    # small spacer paragraph after the table
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(2)
    sp.paragraph_format.line_spacing = 1.0
    return table


def add_figure(doc, path, caption, width_in=6.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(path, width=Inches(width_in))
    add_caption(doc, caption, keep_with_next=False)


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        pf = p.paragraph_format
        pf.line_spacing = 1.25
        pf.space_after = Pt(3)
        pf.left_indent = Cm(0.9)
        _set_run(p.add_run(item), size=12)


def add_reference(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.25
    pf.space_after = Pt(4)
    pf.left_indent = Cm(0.9)
    pf.first_line_indent = Cm(-0.9)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    _set_run(p.add_run(text), size=10.5)


# ---------------------------------------------------------------------------
# document content
# ---------------------------------------------------------------------------

TITLE = "Laptop Inventory and Sales Management System"
AUTHORS = "Houssam Rekibi, Hossain Md Monour"
AFFILIATION = ("School of Computer and Software, Nanjing University of Information "
               "Science & Technology, Jiangsu Nanjing 210044, China")
KEYWORDS = ("relational database design; MySQL; normalization; indexing; "
            "query performance")
ABSTRACT = (
    "Relational databases remain the backbone of transactional business systems, and the "
    "ability to design, implement and evaluate one is a core competence of a computer "
    "science graduate. This report presents the design, implementation and performance "
    "evaluation of a MySQL database for a laptop distribution company that buys laptops "
    "from suppliers, stores them in inventory, sells them to customers, records payments "
    "and tracks shipments. The database contains eight InnoDB tables in third normal form "
    "and Boyce-Codd normal form; integrity is enforced with eight foreign keys, fifteen "
    "CHECK constraints, six UNIQUE constraints and ENUM domains, and three views implement "
    "low-stock alerts, warranty tracking and sales and profit analysis in SQL. The schema "
    "was loaded with a reproducible dataset of 45,324 rows covering six brands and 21,100 "
    "sales over two years and verified by an automated suite of 28 checks, all of which "
    "pass. Query performance was measured with and without fourteen secondary indexes over "
    "twenty iterations per query: selective reporting queries became 2.7 to 14.5 times "
    "faster and examined about twenty times fewer rows, non-selective aggregates did not "
    "benefit, and rewriting a non-sargable date predicate into a range predicate reduced "
    "the execution time by a factor of 11.7. The results show how schema design, indexing "
    "and predicate formulation interact, and the limitations of measurements on a small, "
    "warm-cache dataset are discussed."
)

SECTIONS = []


def H1(t):
    SECTIONS.append(("h1", t))


def H2(t):
    SECTIONS.append(("h2", t))


def H3(t):
    SECTIONS.append(("h3", t))


def P(t):
    SECTIONS.append(("p", t))


def CODE(t):
    SECTIONS.append(("code", t))


def TABLE(caption, headers, rows, widths=None):
    SECTIONS.append(("table", (caption, headers, rows, widths)))


def FIG(path, caption, width=6.0):
    SECTIONS.append(("figure", (path, caption, width)))


def BULLETS(items):
    SECTIONS.append(("bullets", items))


# ============================== 1 Introduction ==============================

H1("1 Introduction")

H2("1.1 Background and Motivation")

P("Database technology is one of the core technologies of information systems. Almost "
  "every organisation stores its operational data in a database management system (DBMS) "
  "and relies on it to keep the data consistent, to answer business questions and to "
  "support daily decisions. For a company that buys and resells laptop computers, the "
  "business process is short but demanding: stock is purchased from several suppliers, "
  "kept in a warehouse, sold to individual and corporate customers, paid for through "
  "different payment methods and finally delivered by a courier. Managing this process in "
  "spreadsheets leads to duplicated records, inconsistent prices, stock levels that do "
  "not match reality, and reports that are produced by hand and cannot be trusted.")

P("A relational database addresses these problems with a schema that describes the "
  "entities of the business and the rules that connect them. Customers, products, "
  "purchases, sales, payments and shipments become tables; the relationships between "
  "them become foreign keys; the rules of the business become constraints; and the "
  "questions of the manager become SQL queries. The design of such a schema, and the "
  "analysis of how it performs under a realistic workload, is the subject of this course "
  "project and of this report.")

P("The project was carried out with MySQL 8.0, a widely used open-source relational "
  "DBMS. All functionality is implemented in SQL: data definition, integrity constraints, "
  "views, queries and indexes. No application layer was written, because the objective of "
  "the course is database design and SQL rather than user interface development.")

H2("1.2 Objectives")

P("The project has five objectives:")
BULLETS([
    "to analyse the requirements of a laptop trading company and to model its business "
    "process as an entity-relationship diagram;",
    "to translate the conceptual model into a normalized relational schema in third "
    "normal form and Boyce-Codd normal form, with primary keys, foreign keys and "
    "domain constraints;",
    "to implement the schema in MySQL and to populate it with a realistic, internally "
    "consistent dataset;",
    "to implement the three required business features — low-stock alerts, warranty "
    "tracking and sales and profit analysis — in SQL, and to demonstrate the main SQL "
    "language features (joins, aggregates, subqueries, indexes);",
    "to measure the performance of the database with and without secondary indexes, to "
    "analyse the query plans and to discuss the results.",
])

H2("1.3 Scope and Report Organisation")

P("The system covers purchasing, inventory, sales, payments, shipments and warranty "
  "tracking for a single company and a single warehouse. It does not cover accounting, "
  "payroll, customer relationship management or a web front end, which are outside the "
  "scope of the course. Section 2 reviews the development of database systems and the "
  "research frontier. Section 4 analyses the requirements of the project, sections 5 and "
  "6 present the conceptual and relational design, section 7 describes the "
  "implementation, section 8 demonstrates the SQL functionality, section 9 reports the "
  "performance measurements and section 10 concludes the report.")

# =================== 2 Database development and evolution ==================

H1("2 Database Development and Evolution")

H2("2.1 File Systems and the First Database Models")

P("Before database management systems, data was stored in files that were processed by "
  "application programs. Each program described the layout of its files, so several "
  "programs kept copies of the same data. This caused redundancy, inconsistency between "
  "copies, and a strong dependency between programs and data: changing a file format "
  "required changing every program that read it. The 1960s introduced the first database "
  "systems to separate data from programs. The hierarchical model, represented by IBM's "
  "IMS (1968), arranged records in tree structures, and the network model of the "
  "CODASYL committee (1969) allowed a record to have several parents. Both models were "
  "navigational: a program had to follow explicit pointers to find a record, so queries "
  "were written as access paths rather than as logical questions.")

H2("2.2 The Relational Model and the Standardization of SQL")

P("The relational model proposed by Codd in 1970 changed the way data was viewed. A "
  "database is a collection of relations (tables); each relation has a schema, each tuple "
  "(row) is an element of that relation, and the user describes the result he wants "
  "rather than the path to it. The model rests on the mathematical concepts of set theory "
  "and first-order logic and offers two query languages of equal expressive power: "
  "relational algebra and relational calculus. Codd also introduced the notion of "
  "normalization that later evolved into first, second and third normal form and the "
  "Boyce-Codd normal form. The entity-relationship model of Chen (1976) complemented the "
  "relational model at the design level by representing entities and relationships "
  "graphically and mapping them to tables.")

P("The practical breakthrough came with the System R prototype at IBM, which introduced "
  "SQL and showed that a declarative language could be translated into efficient access "
  "plans by an optimizer. Ingres implemented a different query language, QUEL, and the "
  "competition between the two systems established cost-based optimization, index "
  "structures such as B+ trees and hashing, and transaction management as the core of "
  "relational technology. SQL became the standard language: ISO/IEC 9075 was first "
  "published in 1987 and has been revised several times (SQL-92, SQL:1999, SQL:2003, "
  "SQL:2008, SQL:2011, SQL:2016 and SQL:2023), adding features such as outer joins, "
  "recursive queries, triggers, window functions, JSON support and temporal tables.")

H2("2.3 Transaction Management, Distributed and Parallel Databases")

P("A relational DBMS is not only a query engine; it is also responsible for the "
  "correctness of concurrent updates and for recovery from failures. The ACID properties "
  "(atomicity, consistency, isolation, durability) became the contract of a transaction. "
  "Systems implement them with write-ahead logging and the ARIES recovery algorithm, "
  "strict two-phase locking or multiversion concurrency control, and isolation levels "
  "that trade consistency for concurrency. During the 1980s and 1990s, research moved to "
  "distributed databases: data is partitioned across sites, transactions are coordinated "
  "by two-phase commit, and replication provides availability. Parallel database "
  "systems such as Gamma and Teradata pioneered shared-nothing architectures, data "
  "partitioning and parallel join algorithms that are still used in modern analytic "
  "systems.")

H2("2.4 NoSQL, Big Data and NewSQL")

P("The growth of web applications in the 2000s produced workloads that did not fit the "
  "traditional single-server relational model: very large volumes of semi-structured "
  "data, high write rates and a preference for availability over strict consistency. "
  "Google's Bigtable (2006) and Amazon's Dynamo (2007) introduced the column-family and "
  "key-value stores that are now called NoSQL systems, and the CAP theorem framed the "
  "trade-off between consistency, availability and partition tolerance. Document stores "
  "such as MongoDB and graph stores such as Neo4j followed. At the same time, Stonebraker "
  "and Hellerstein (2005) argued that the relational model had not been displaced but "
  "that many NoSQL systems were reinventing its features with fewer guarantees. The "
  "following decade saw NewSQL and distributed SQL systems such as Spanner (2013) and "
  "CockroachDB, which combine horizontal scalability with ACID transactions. This history "
  "explains why the relational model, normalized schemas and SQL are still the standard "
  "for transactional business data and why the present project is built on MySQL.")

# ================ 3 Modern database technologies and frontier ==============

H1("3 Modern Database Technologies and Frontier Research")

H2("3.1 Cloud-Native and Serverless Database Systems")

P("Database systems are increasingly deployed in the cloud and designed for it. "
  "Cloud-native databases separate compute from storage so that both can be scaled "
  "independently and replicated across availability zones. Amazon Aurora applies this "
  "idea to a log-structured storage service shared by several database instances; "
  "PolarDB and other cloud systems use similar designs with remote, replicated storage. "
  "Serverless offerings (for example Azure SQL Database serverless or Aurora Serverless) "
  "scale compute automatically and charge per second of use, which changes the cost "
  "model of a database. Multi-tenancy, automatic backup and point-in-time recovery, "
  "read replicas and global distribution have become standard expectations. Research "
  "in this area focuses on resource management, on the placement of computation close to "
  "the data, and on disaggregated storage engines that can serve many tenants with "
  "predictable latency.")

H2("3.2 In-Memory, Columnar and HTAP Systems")

P("Analytical queries scan large numbers of rows but touch few columns, which is "
  "inefficient in a row-oriented storage engine built for transactions. C-Store "
  "(Stonebraker et al., 2005) and MonetDB demonstrated the advantages of column-oriented "
  "storage, compression and late materialization for analytics. In-memory systems such "
  "as SAP HANA and HyPer keep data in main memory and exploit the memory hierarchy. "
  "HyPer showed that compiling a query into machine code (Neumann, 2011) and later "
  "vectorized execution (Kersten et al., 2018) can produce an order-of-magnitude "
  "improvement over interpreted execution. Hybrid transactional/analytical processing "
  "(HTAP) systems attempt to serve both workloads on one database, either with separate "
  "row and column stores kept in sync or with a single format that supports both. The "
  "boundary between transactional and analytical systems is one of the most active "
  "research areas, because maintaining a second analytical copy of the data is a "
  "well-known operational burden.")

H2("3.3 Vector Databases and AI-Augmented Data Management")

P("The latest wave of database research is driven by machine learning. Embedding models "
  "map unstructured objects (text, images, products) to high-dimensional vectors, and "
  "nearest-neighbour search in this space has become a database primitive. Approximate "
  "nearest-neighbour indexes such as HNSW (Malkov and Yashunin, 2020) and inverted-file "
  "structures are now offered by specialised vector databases (Milvus, Pinecone, "
  "Weaviate) and by extensions of relational systems such as pgvector; Pan et al. (2023) "
  "survey the query processing and storage techniques of these systems. In parallel, "
  "learned components enter the DBMS itself: learned index structures replace or "
  "complement B+ trees, self-driving DBMS prototypes (Pavlo et al., 2017) try to tune "
  "and optimize a system automatically, and large language models are beginning to be "
  "used to translate natural language questions into SQL. These developments raise new "
  "questions about correctness, cost models and evaluation, but they build on the same "
  "relational foundations.")

H2("3.4 Implications for the Present Project")

P("The technologies described above assume a data volume and a workload that are far "
  "beyond a course project. For a small trading company with some tens of thousands of "
  "transactions per year, a single-node relational database is the appropriate choice: "
  "it provides ACID transactions, declarative queries, mature indexing and a simple "
  "operational model. The project therefore concentrates on what remains valid "
  "independently of scale: a normalized schema, explicit integrity constraints, "
  "set-based SQL and an understanding of how indexes and query plans work. The "
  "performance measurements of section 9 show both the value and the limits of indexing "
  "on a small dataset, which is exactly the kind of trade-off that a database designer "
  "must be able to explain.")

# ==================== 4 Project requirements and analysis ==================

H1("4 Project Requirements and System Analysis")

H2("4.1 Business Process Analysis")

P("The company buys laptops from wholesale distributors in China and resells them to "
  "individual customers and to small companies. The process starts when a purchase "
  "manager orders a lot of a particular laptop model from a supplier. The lot is "
  "received into the warehouse and recorded with its quantity, date and actual unit "
  "price; the supplier is paid by bank transfer or credit card. The sales staff sell "
  "laptops from stock to customers: each sale records the product, the quantity, the "
  "unit price actually charged and the date. The customer pays by cash, card, bank "
  "transfer or online payment, possibly in several instalments, and the finance "
  "department reconciles the payments. Finally the warehouse packs the order and hands "
  "it to a courier; the shipment is tracked with the carrier's tracking number until it "
  "is delivered, returned or still in transit. Because laptops carry a manufacturer "
  "warranty, the company also needs to know which units are still under warranty and "
  "which warranties have expired.")

P("Two aspects of this process drive the design. First, a product is not just a name: "
  "the same model can exist with different processors, memory, storage and condition "
  "(new, refurbished or used), and each configuration has its own cost, price and "
  "warranty. Second, stock is not a constant attribute of a product: it changes with "
  "every purchase and every sale, so it must be derived from those documents and kept "
  "separately in an inventory table.")

H2("4.2 Functional Requirements")

P("Table 1 summarises the functional requirements derived from the business process and "
  "the database objects that implement them. The three features required by the course "
  "(low-stock alert, warranty tracking, sales and profit analysis) correspond to F7 to "
  "F9 and are implemented as SQL views, so that they can be used by any client.")
TABLE("Table 1: Functional requirements and their implementation",
      ["ID", "Requirement", "Implementation"],
      [["F1", "Register suppliers and their contact data", "table suppliers"],
       ["F2", "Register laptop configurations with prices and warranty", "table products"],
       ["F3", "Record purchase lots and supplier payments", "tables purchases, payments"],
       ["F4", "Track stock and a reorder threshold per product", "table inventory"],
       ["F5", "Register customers and record sales", "tables customers, sales"],
       ["F6", "Record customer payments and shipments", "tables payments, shipments"],
       ["F7", "Identify products below the minimum stock level", "view v_low_stock"],
       ["F8", "Identify expired, expiring and active warranties", "view v_warranty_status"],
       ["F9", "Revenue, cost, gross profit, best sellers, monthly summary", "view v_sales_profit + aggregates"],
       ["F10", "Answer the ten business queries of the assignment", "queries.sql part 7"]],
      widths=[1.2, 8.6, 5.2])

H2("4.3 Non-Functional Requirements")

P("The non-functional requirements follow from the course constraints and from good "
  "database practice:")
BULLETS([
    "Integrity: invalid references, negative prices, quantities below one and payments "
    "that refer to neither a sale nor a purchase must be rejected by the DBMS itself, "
    "not by an application.",
    "Consistency of derived data: the stored stock of a product must equal the quantity "
    "purchased minus the quantity sold; a check query verifies this invariant.",
    "Performance: the reporting queries must run in milliseconds on the sample dataset "
    "and must use indexes where indexes help.",
    "Simplicity: eight tables are sufficient; no additional table is introduced unless "
    "normalization or a requirement demands it.",
    "Reproducibility: the whole database must be recreated from SQL scripts and a "
    "deterministic data generator.",
    "Portability and clarity: standard SQL, explicit data types, no vendor-specific "
    "procedural code beyond views and ENUM domains.",
])

H2("4.4 Development Environment")

P("The database was developed on MySQL 8.0.46 Community Server with the InnoDB storage "
  "engine, the utf8mb4 character set and the mex_0900_ai_ci collation. The command-line "
  "client was used to run the scripts, to inspect the plans with EXPLAIN and to read the "
  "handler counters. The sample data are produced by a Python generator and the "
  "performance measurements by a small Python benchmark driver using PyMySQL. All "
  "scripts and measurement files are kept together with the report, so that every "
  "number in the text and in the tables can be traced back to a recorded test run.")

# ============================= 5 Database design ===========================

H1("5 Database Design")

H2("5.1 Design Method")

P("The design followed the classical three-level process. The conceptual level "
  "describes the business in terms of entities and relationships and is represented by "
  "the entity-relationship diagram of section 6.1. The logical level translates this "
  "diagram into relations and checks the result against the normal forms. The physical "
  "level chooses data types, indexes, storage engine and constraints for MySQL. "
  "Normalization was applied before the physical design, so that redundancy is removed "
  "by construction rather than corrected afterwards.")

H2("5.2 Entities and Attributes")

P("Eight entities were identified. Table 2 lists them with their most important "
  "attributes; the complete schema is given in section 6.2 and in database/schema.sql.")
TABLE("Table 2: Entities and main attributes",
      ["Entity", "Main attributes", "Role"],
      [["suppliers", "supplier_id, supplier_name, contact_person, phone, email, city, province, address", "master data"],
       ["products", "product_id, brand, model, cpu, gpu, ram_gb, storage_gb, condition_type, purchase_price, selling_price, warranty_start, warranty_end", "master data"],
       ["inventory", "inventory_id, product_id, available_quantity, min_stock_threshold, last_updated", "stock state"],
       ["purchases", "purchase_id, supplier_id, product_id, quantity, purchase_date, purchase_price", "purchase documents"],
       ["customers", "customer_id, customer_name, phone, email, address, city, customer_type", "master data"],
       ["sales", "sale_id, customer_id, product_id, quantity, selling_price, sale_date", "sales documents"],
       ["payments", "payment_id, sale_id, purchase_id, amount, payment_date, payment_method, payment_status", "financial documents"],
       ["shipments", "shipment_id, sale_id, shipping_company, tracking_number, shipping_date, delivery_status", "logistics documents"]],
      widths=[2.4, 9.6, 3.0])

H2("5.3 Normalization Analysis")

P("Normalization was checked step by step. The first normal form requires that every "
  "attribute contains a single atomic value and that no relation has repeating groups. "
  "The schema satisfies this rule: a purchase row describes one product lot and a sale "
  "row describes one product line, so neither table contains a list of items. City and "
  "province are separate attributes because they are queried independently, while the "
  "street address is kept as a single attribute because it is only displayed.")

P("The second normal form requires that every non-key attribute depends on the whole "
  "primary key. All tables use a single-column surrogate primary key, so partial "
  "dependencies cannot occur. The only composite key is the candidate key "
  "uq_products_config (brand, model, cpu, ram_gb, storage_gb, condition_type) of the "
  "products table. Every attribute of products — the GPU, the prices and the warranty "
  "dates — depends on the complete configuration rather than on the brand or the model "
  "alone: a ThinkPad E14 with an i5 processor and 16 GB of memory is a different "
  "product, with a different cost, from the same model with an i7 processor. The "
  "composite key therefore satisfies the second normal form.")

P("The third normal form requires that no non-key attribute depends transitively on "
  "the primary key. This is where the design decisions are most visible. The supplier's "
  "name, contact person and address are stored only in suppliers; the purchases table "
  "keeps only supplier_id, because storing the supplier name in a purchase would "
  "duplicate the name for every lot and would make a name change an update of many "
  "rows. In the same way the product description, the catalogue prices and the warranty "
  "dates are stored only in products, and the customer data only in customers. Derived "
  "values are not stored: the amount of a sale (quantity times selling_price), the "
  "shortage of a product (threshold minus available quantity) and the profit of a sale "
  "are computed by queries and views. The stock itself is kept in its own table, "
  "because it is not determined by the product specification but by the purchases and "
  "sales, and it changes over time.")

P("Finally, the schema satisfies the Boyce-Codd normal form: every determinant is a "
  "candidate key. In products the determinant of the unique constraint is the complete "
  "configuration, and product_id is a surrogate candidate key; in inventory product_id "
  "is unique, which represents the one-to-one relationship with products and is a "
  "candidate key; in payments the only candidate key is payment_id, because the pair "
  "(sale_id, purchase_id) is not a key: both columns are nullable and a sale may be "
  "paid in several instalments.")

H2("5.4 Deliberate Denormalization and Its Justification")

P("Two columns look redundant at first sight and were kept for business reasons. The "
  "products table stores purchase_price and selling_price, and the purchases and sales "
  "tables store the actual price of each document. These values are not the same fact: "
  "products.purchase_price is the reference cost used for pricing and for the profit "
  "view, while purchases.purchase_price is the cost actually negotiated for a specific "
  "lot; products.selling_price is the catalogue price and sales.selling_price is the "
  "price charged after a discount. Keeping both allows the company to analyse discounts "
  "and price changes over time. The alternative — storing only the transaction prices "
  "and computing the catalogue price as an aggregate — would make the catalogue "
  "unreadable without a scan of the sales table.")

P("The second case is inventory.available_quantity, which is derived from purchases "
  "minus sales. Storing it is a controlled denormalization: a stock check is the most "
  "frequent operation of the system, and computing it from two large tables for every "
  "product would be expensive. The risk of inconsistency is accepted and controlled by "
  "a data-quality query (queries.sql, part 10) that recomputes the value for every "
  "product and reports any difference; the test suite asserts that the number of "
  "mismatches is zero.")

H2("5.5 Integrity Constraints and Data Types")

P("Integrity is enforced at the database level. Each table has a primary key; eight "
  "foreign keys connect the tables and declare what should happen when a referenced row "
  "is updated or deleted. Master data (suppliers, products, customers) is protected by "
  "ON DELETE RESTRICT, so a product that has been sold cannot be deleted; shipments and "
  "payments of a sale are removed with the sale (ON DELETE CASCADE) where the business "
  "allows it. The payments table required special care: its foreign keys use the "
  "default NO ACTION because MySQL does not permit a referential action on a column that "
  "participates in a CHECK constraint (error 3823), and because deleting a paid sale "
  "should be a deliberate decision. The exclusive relationship between payments and "
  "sales/purchases is enforced by the check constraint chk_payments_reference, which "
  "requires exactly one of sale_id and purchase_id to be set.")

P("Domain rules are expressed with CHECK constraints and ENUM domains: prices and "
  "amounts must be non-negative or positive, quantities must be positive, the warranty "
  "end date cannot precede the start date, the tracking number cannot be empty and the "
  "payment and delivery statuses can take only the values defined by the business. "
  "Money is stored as DECIMAL(10,2) or DECIMAL(12,2) and never as a floating-point type, "
  "because binary floating point cannot represent decimal fractions exactly and rounding "
  "errors would accumulate in financial sums. Dates use the DATE type, which is "
  "sufficient because no time of day is recorded, and reduces the size of the indexes. "
  "Identifiers use unsigned integers of the smallest size that fits: SMALLINT for "
  "products, INT for documents. Table 3 summarises the constraints.")

TABLE("Table 3: Summary of integrity constraints",
      ["Table", "Constraints", "Purpose"],
      [["suppliers", "PK, uq_suppliers_name, uq_suppliers_email, chk_suppliers_phone", "no duplicate supplier; phone format"],
       ["products", "PK, uq_products_config, 5 CHECK constraints", "one row per configuration; valid prices and dates"],
       ["inventory", "PK, uq_inventory_product, FK product_id, chk_inventory_threshold", "one stock row per product"],
       ["purchases", "PK, 2 FK, chk_purchases_quantity, chk_purchases_price", "valid supplier, product and quantity"],
       ["customers", "PK, uq_customers_email, chk_customers_phone", "unique e-mail; phone format"],
       ["sales", "PK, 2 FK, chk_sales_quantity, chk_sales_price", "valid customer, product and quantity"],
       ["payments", "PK, 2 FK, chk_payments_reference, chk_payments_amount", "sale XOR purchase; positive amount"],
       ["shipments", "PK, uq_shipments_tracking, FK sale_id, chk_shipments_tracking", "unique tracking number"]],
      widths=[2.2, 8.4, 4.4])

# ==================== 6 ER diagram and relational model ===================

H1("6 ER Diagram and Relational Model")

H2("6.1 Entity-Relationship Diagram")

P("Figure 1 shows the entity-relationship diagram of the database in crow's-foot "
  "notation. Rectangles represent entities and list their attributes with the primary "
  "key (PK), foreign keys (FK) and unique keys (UQ) marked; the line between two "
  "entities indicates the relationship, with a single bar at the \"one\" side and a "
  "crow's foot at the \"many\" side.")
FIG("documentation/ER_diagram_report.png", "Figure 1: Entity-relationship diagram of the Laptop Inventory and Sales Management System (key attributes shown)", 6.3)

P("The diagram contains eight relationships. A supplier supplies many purchases, and each "
  "purchase refers to exactly one supplier; a product is purchased in many purchases and "
  "sold in many sales; each product has exactly one inventory row, which is the only "
  "one-to-one relationship of the schema; a customer places many sales; a sale is paid "
  "by one or more payments and shipped in one or more shipments. The payments entity has "
  "two nullable foreign keys, sale_id and purchase_id, and a check constraint that makes "
  "them mutually exclusive: a payment settles either a sale (money received) or a "
  "purchase (money paid to a supplier), never both and never neither.")

P("This design was preferred to two separate tables, sale_payments and "
  "purchase_payments, for three reasons. The attributes of a payment are identical in "
  "both cases (amount, date, method, status), so two tables would duplicate the "
  "definition and every query that reports cash flow would need a union. The exclusive "
  "relationship is preserved by the check constraint, and the two nullable foreign keys "
  "keep referential integrity in both directions. The cost is that a payment row has a "
  "nullable column, which is acceptable for a table of this size.")

H2("6.2 Relational Model")

P("The relational model below is the direct translation of the diagram. Each entity "
  "becomes a relation, each relationship becomes a foreign key, and the primary key of "
  "every relation is a surrogate identifier:")
CODE("""suppliers   (supplier_id PK, supplier_name UQ, contact_person, phone, email UQ,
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
             CHECK (sale_id XOR purchase_id))

shipments   (shipment_id PK, sale_id FK->sales, shipping_company,
             tracking_number UQ, shipping_date, delivery_status)""")

H2("6.3 Relationship Summary")

P("Table 4 summarises the cardinality and the rule of each relationship together with "
  "the foreign key that implements it.")
TABLE("Table 4: Relationships, cardinality and implementing foreign keys",
      ["Relationship", "Cardinality", "Foreign key", "Business rule"],
      [["supplier – purchase", "1 : N", "purchases.supplier_id", "each lot has one supplier"],
       ["product – purchase", "1 : N", "purchases.product_id", "one product per purchase lot"],
       ["product – inventory", "1 : 1", "inventory.product_id (UQ)", "one stock row per product"],
       ["customer – sale", "1 : N", "sales.customer_id", "each sale has one customer"],
       ["product – sale", "1 : N", "sales.product_id", "one product per sale line"],
       ["sale – payment", "1 : N", "payments.sale_id (NULL)", "one or more payments per sale"],
       ["purchase – payment", "1 : N", "payments.purchase_id (NULL)", "one or more payments per purchase"],
       ["sale – shipment", "1 : N", "shipments.sale_id", "one or more shipments per sale"]],
      widths=[4.2, 2.0, 4.4, 4.4])

# ========================== 7 Database implementation ======================

H1("7 Database Implementation")

H2("7.1 Physical Schema and Scripts")

P("The database is created by four SQL scripts. schema.sql drops and recreates the "
  "database laptop_management with the eight tables, their constraints and the three "
  "views; sample_data.sql inserts the data inside a single transaction; indexes.sql "
  "creates the fourteen secondary indexes used by reporting; queries.sql demonstrates "
  "the SQL functionality and contains the data-quality checks. The sample data were "
  "produced once by a data-generation program with a fixed seed, and a test script "
  "rebuilds the database and verifies it. Every table is created with "
  "ENGINE=InnoDB and the utf8mb4 character set, so that the same configuration is used "
  "for all objects and no table depends on a default setting of the server.")

CODE("""CREATE TABLE payments (
    payment_id     INT UNSIGNED   NOT NULL AUTO_INCREMENT,
    sale_id        INT UNSIGNED   NULL,
    purchase_id    INT UNSIGNED   NULL,
    amount         DECIMAL(12, 2) NOT NULL,
    payment_date   DATE           NOT NULL,
    payment_method ENUM('Cash', 'Bank Transfer', 'Credit Card',
                        'Debit Card', 'Online Payment') NOT NULL,
    payment_status ENUM('Pending', 'Paid', 'Failed', 'Refunded')
                   NOT NULL DEFAULT 'Pending',
    PRIMARY KEY (payment_id),
    KEY idx_payments_sale (sale_id),
    KEY idx_payments_purchase (purchase_id),
    CONSTRAINT fk_payments_sale     FOREIGN KEY (sale_id)     REFERENCES sales (sale_id),
    CONSTRAINT fk_payments_purchase FOREIGN KEY (purchase_id) REFERENCES purchases (purchase_id),
    CONSTRAINT chk_payments_reference
        CHECK ((sale_id IS NOT NULL AND purchase_id IS NULL)
            OR (sale_id IS NULL AND purchase_id IS NOT NULL)),
    CONSTRAINT chk_payments_amount CHECK (amount > 0)
) ENGINE = InnoDB;""")

H2("7.2 Sample Data")

P("The sample dataset is generated by a program with a fixed random seed, so that the "
  "file is reproducible and the measurements reported in section 9 can be repeated. The "
  "generator does not produce independent random rows: it simulates the business process "
  "so that the data are consistent with each other. Products are created first: 130 new "
  "configurations covering 43 models of six brands, plus 20 refurbished or used units "
  "cloned from existing configurations with a lower price and a shorter warranty. "
  "Warranty start dates are spread over 2025 and 2026 and the warranty length depends on "
  "the product class, which produces 110 active, 9 expiring-soon and 31 expired "
  "warranties at the reference date of 18 December 2026.")

P("Purchases are then generated for every product in one to five lots, with the first lot "
  "always dated before the first sale of that product and with lot prices varying by "
  "about five percent around the reference cost. Sales are generated last: 21,100 sales "
  "between January 2025 and December 2026, with a growing trend and seasonal peaks in "
  "September, November and December, quantities between one and five units, a discount "
  "of up to ten percent on the catalogue price, and customers chosen only among those "
  "registered before the sale date. Two recently added products are deliberately left "
  "unsold, and 26 customers registered in November 2026 have not ordered yet; both "
  "groups make the outer-join and NOT EXISTS demonstrations return rows. The stock of "
  "every product is then computed as the quantity purchased minus the quantity sold, and "
  "fourteen products are left below their reorder threshold, two of them with zero "
  "stock, so that the low-stock feature returns a meaningful result. Finally one "
  "payment is recorded for every sale and every purchase, and one shipment for every "
  "sale. Table 5 lists the resulting volumes.")

TABLE("Table 5: Size of the sample dataset",
      ["Table", "Rows", "Notes"],
      [["suppliers", "12", "distributors in Shenzhen, Shanghai, Nanjing, Hong Kong, ..."],
       ["products", "150", "130 new, 10 refurbished, 10 used; 6 brands, 43 models"],
       ["inventory", "150", "one row per product; 14 below threshold"],
       ["purchases", "532", "1–5 lots per product"],
       ["customers", "800", "680 individual, 120 corporate"],
       ["sales", "21,100", "27,496 units, 2025-01-01 – 2026-12-15"],
       ["payments", "21,632", "21,100 customer payments and 532 supplier payments"],
       ["shipments", "21,100", "one shipment per sale"],
       ["Total", "45,324", "≈ 11.4 MB including indexes"]],
      widths=[2.6, 2.2, 10.2])

H2("7.3 Implementation of the Three Required Features")

P("Low-stock alert. The view v_low_stock joins products with inventory and returns the "
  "products whose available quantity is below the reorder threshold, together with the "
  "missing quantity and a three-level alert classification. The classification uses the "
  "CASE expression: a product with zero stock is Out of Stock, a product below half of "
  "its threshold is Critical and the others are Low. On the sample data the view returns "
  "14 products: 2 out of stock, 9 critical and 3 low, with a maximum shortage of 15 "
  "units. The same logic is also written as a plain query in queries.sql, so that the "
  "view can be checked against an independent formulation.")
CODE("""CREATE OR REPLACE VIEW v_low_stock AS
SELECT p.product_id, p.brand, p.model, p.condition_type,
       i.available_quantity, i.min_stock_threshold,
       (i.min_stock_threshold - i.available_quantity) AS shortage_quantity,
       CASE WHEN i.available_quantity = 0                          THEN 'Out of Stock'
            WHEN i.available_quantity < i.min_stock_threshold / 2  THEN 'Critical'
            ELSE 'Low' END AS alert_level
FROM products AS p
JOIN inventory AS i ON i.product_id = p.product_id
WHERE i.available_quantity < i.min_stock_threshold;""")

P("Warranty tracking. The view v_warranty_status computes the number of days remaining "
  "until the end of the warranty with DATEDIFF and classifies the product as Expired, "
  "Expiring Soon (30 days or fewer) or Active. Because the view calls CURRENT_DATE(), "
  "the classification is always relative to the day of the query, which is what a "
  "warranty desk needs; the result is 31 expired, 9 expiring soon and 110 active "
  "products at the reference date.")
CODE("""CREATE OR REPLACE VIEW v_warranty_status AS
SELECT p.product_id, p.brand, p.model, p.condition_type,
       p.warranty_start, p.warranty_end,
       DATEDIFF(p.warranty_end, CURRENT_DATE()) AS days_remaining,
       CASE WHEN p.warranty_end < CURRENT_DATE()                THEN 'Expired'
            WHEN DATEDIFF(p.warranty_end, CURRENT_DATE()) <= 30 THEN 'Expiring Soon'
            ELSE 'Active' END AS warranty_status
FROM products AS p;""")

P("Sales and profit analysis. The view v_sales_profit joins each sale with its product "
  "and customer and computes three measures per sale line: revenue (quantity times the "
  "price charged), cost of goods sold (quantity times the reference purchase cost) and "
  "gross profit (their difference). Aggregate queries on top of this view produce the "
  "totals, the profit by brand, the best-selling products and the monthly summary. On "
  "the sample data the company achieved a revenue of 32,278,999.24 USD on 27,496 units, "
  "a cost of goods sold of 28,984,405.93 USD and a gross profit of 3,294,593.31 USD, a "
  "margin of 10.21 percent. Lenovo is the best-selling brand with 6,381 units and "
  "7,742,715.57 USD of revenue. These figures are the output of the following query, not "
  "input values of the data set.")
CODE("""SELECT ROUND(SUM(revenue), 2)      AS total_revenue,
       ROUND(SUM(cost_of_goods), 2) AS total_cost_of_goods,
       ROUND(SUM(gross_profit), 2)  AS gross_profit,
       ROUND(SUM(gross_profit) / SUM(revenue) * 100, 2) AS gross_margin_percent
FROM v_sales_profit;""")

H2("7.4 Implementation Issues and Solutions")

P("Several problems appeared during the implementation and influenced the final design. "
  "Table 6 lists them with the solution adopted. The most interesting ones concern the "
  "reserved word condition, which had to be renamed condition_type because CONDITION is "
  "part of the MySQL grammar for handlers; the interaction between CHECK constraints and "
  "referential actions, which MySQL rejects with error 3823 and which forced the two "
  "payment foreign keys to use the default NO ACTION; and the question of the composite "
  "payment index, which was decided by measurement rather than by intuition (section 9).")
TABLE("Table 6: Implementation issues and solutions",
      ["Problem", "Error / symptom", "Solution"],
      [["condition is a reserved word", "syntax error in CREATE TABLE", "renamed to condition_type"],
       ["referential action on a column in a CHECK constraint", "ERROR 3823", "payments FKs use NO ACTION; XOR check kept"],
       ["view did not expose condition_type", "ERROR 1054", "added the column to v_sales_profit"],
       ["selling price below cost after a random discount", "inconsistent data", "price clamped to at least cost × 1.02"],
       ["CREATE INDEX IF NOT EXISTS is MariaDB syntax", "syntax error in MySQL", "plain CREATE INDEX in indexes.sql"],
       ["duplicate product configurations", "unique key violation", "variants de-duplicated in the generator"]],
      widths=[5.6, 3.8, 5.6])

# ========================= 8 SQL functionality ============================

H1("8 SQL Functionality and Examples")

H2("8.1 Data Definition and Modification")

P("The script queries.sql is organised in ten parts. Part 1 creates a temporary table with "
  "CREATE TEMPORARY TABLE and fills it with INSERT ... SELECT, which demonstrates data "
  "definition and data manipulation without changing the permanent schema. Part 2 "
  "demonstrates INSERT, UPDATE and DELETE as one business scenario: a new customer "
  "places an order, the sale, payment and shipment rows are inserted, the customer "
  "changes one unit to two units and receives a five percent discount, the sale and the "
  "payment are updated accordingly, and the records are then deleted in the order "
  "required by the foreign keys. The scenario ends with a transaction commit and a check "
  "that the demonstration rows no longer exist, so running the script leaves the sample "
  "data unchanged.")
CODE("""-- the customer changes the order from 1 to 2 units and gets a discount
UPDATE sales
SET quantity = 2, selling_price = ROUND(selling_price * 0.95, 2)
WHERE sale_id = @demo_sale_id;

UPDATE payments
SET amount = (SELECT quantity * selling_price FROM sales WHERE sale_id = @demo_sale_id)
WHERE sale_id = @demo_sale_id;

DELETE FROM shipments WHERE sale_id = @demo_sale_id;
DELETE FROM payments  WHERE sale_id = @demo_sale_id;
DELETE FROM sales     WHERE sale_id = @demo_sale_id;
DELETE FROM customers WHERE customer_id = @demo_customer_id;""")

H2("8.2 Joins and Aggregate Functions")

P("The reporting queries combine the tables with inner and outer joins and summarise the "
  "result with GROUP BY, HAVING and aggregate functions. The query below answers the "
  "question \"which brand sells most?\" and returns both the number of units and the "
  "revenue, because the two measures can disagree when expensive gaming laptops dominate "
  "the revenue of a brand that sells fewer units. Table 7 gives the result on the sample "
  "data.")

CODE("""SELECT p.brand,
       SUM(s.quantity)                             AS units_sold,
       ROUND(SUM(s.quantity * s.selling_price), 2) AS revenue
FROM sales AS s
JOIN products AS p ON p.product_id = s.product_id
GROUP BY p.brand
ORDER BY units_sold DESC;""")

TABLE("Table 7: Units sold and revenue per brand (sample data)",
      ["Brand", "Units sold", "Revenue (USD)"],
      [["Lenovo", "6,381", "7,742,715.57"],
       ["ASUS", "5,215", "6,530,802.54"],
       ["HP", "4,692", "5,022,461.77"],
       ["Acer", "4,588", "4,903,467.90"],
       ["Dell", "4,345", "5,190,782.96"],
       ["MSI", "2,275", "2,888,768.50"]],
      widths=[3.0, 3.0, 4.0])

P("Outer joins are used for the opposite kind of question: which customers have never "
  "bought anything, and which products have never been sold. A LEFT JOIN from customers "
  "to sales followed by the condition \"sale_id IS NULL\" returns the 26 customers "
  "registered in November 2026 who have not ordered yet; the same pattern with products "
  "returns the two recently added products that have not been sold. Without the outer "
  "join these rows would silently disappear, because an inner join only keeps the rows "
  "that have a match.")

H2("8.3 Subqueries")

P("Subqueries are used in three situations. Scalar subqueries compare a row with an "
  "aggregate of the whole table, for example the products whose selling price is above "
  "the catalogue average. Correlated subqueries answer a per-row question, for example "
  "the most recent sale of each product:")
CODE("""SELECT s.product_id, p.brand, p.model, s.sale_id, s.sale_date, s.quantity
FROM sales AS s
JOIN products AS p ON p.product_id = s.product_id
WHERE s.sale_date = (SELECT MAX(s2.sale_date)
                     FROM sales AS s2
                     WHERE s2.product_id = s.product_id)
ORDER BY s.product_id;""")

P("Finally, EXISTS and NOT EXISTS express the \"there is no such row\" conditions of the "
  "outer-join examples above; the optimizer usually rewrites both formulations into the "
  "same plan, which is why the NOT EXISTS version is kept as an alternative in the "
  "script. Derived tables are used to compare each brand with the average brand "
  "revenue, a query that has no equivalent with a single GROUP BY because aggregate "
  "functions cannot be nested directly.")

H2("8.4 Index Creation and Verification")

P("Indexes are created with CREATE INDEX in indexes.sql; the script also shows how to "
  "verify that an index is used. The statements below create a temporary index on the "
  "customer phone number, display it in the index catalogue, check the plan of a lookup "
  "by phone and drop it again, so that queries.sql can be re-executed on any copy of "
  "the database.")
CODE("""CREATE INDEX idx_customers_phone ON customers (phone);
SHOW INDEX FROM customers WHERE Key_name = 'idx_customers_phone';
EXPLAIN SELECT customer_id, customer_name FROM customers
        WHERE phone = '+86-13812345678';
DROP INDEX idx_customers_phone ON customers;""")

P("In the EXPLAIN output the access type is ref, the key column names the new index and "
  "the rows column shows the estimated number of rows examined, which drops from the size "
  "of the whole table to the number of customers with that phone number. This is the "
  "same reasoning that is applied in section 9 to the fourteen permanent indexes.")

# ==================== 9 Performance analysis and optimization ==============

H1("9 Performance Analysis and Optimization")

H2("9.1 Environment and Method")

P("The measurements were taken on the database described in section 7 with a Python "
  "driver that connects to MySQL through PyMySQL. The server runs MySQL 8.0.46 with "
  "InnoDB, a buffer pool of 128 MB and a page size of 16 KB, on a machine with an AMD "
  "Ryzen 7 PRO 5850U processor and 14 GiB of memory; the client and the server run on the "
  "same host and communicate through a Unix socket, so the measured time contains no "
  "network latency. The dataset contains 45,324 rows and occupies about 11.4 MB including "
  "indexes, which is much smaller than the buffer pool: every measurement is therefore a "
  "warm-cache measurement.")

P("Two configurations were compared. In the configuration named without_indexes, the "
  "fourteen secondary indexes of indexes.sql are dropped; primary keys, unique keys and "
  "the indexes that InnoDB creates automatically for foreign keys remain, because they "
  "cannot be removed. In the configuration named with_indexes all fourteen indexes are "
  "present. After each change ANALYZE TABLE updates the optimizer statistics. Every "
  "query was executed twice as a warm-up and then twenty times; the median of the "
  "wall-clock time around the execution and the fetching of the result is reported, "
  "together with the minimum and maximum. For each query the InnoDB handler counters were "
  "read before and after an execution: Handler_read_rnd_next counts the rows read by a "
  "full scan, Handler_read_key the index look-ups and Handler_read_next the index "
  "entries read in a range scan. The EXPLAIN plan was recorded in both configurations.")

H2("9.2 Query Execution Time With and Without Indexes")

P("Table 8 reports the median execution time of the eight benchmark queries in the two "
  "configurations and the resulting speed-up. The queries were chosen to represent the "
  "operations of the application: filtering products by brand and price (B1), aggregating "
  "one month of sales (B2), listing the latest sales (B3), counting shipments by status "
  "(B4), summing payments in a date window (B5), joining sales and products (B6), "
  "searching customers by name prefix (B7) and joining three tables for a revenue "
  "analysis by city (BX1).")

TABLE("Table 8: Median execution time with and without secondary indexes (20 iterations)",
      ["Query", "Without indexes (ms)", "With indexes (ms)", "Speed-up"],
      [["B1 product lookup by brand and price", "0.72", "0.70", "1.0×"],
       ["B2 one month of sales aggregated", "11.76", "1.32", "8.9×"],
       ["B3 ten most recent sales", "8.85", "0.61", "14.5×"],
       ["B4 shipments count by status", "5.72", "0.83", "6.9×"],
       ["B5 paid payments in a two-month window", "14.72", "5.39", "2.7×"],
       ["B6 join: revenue by brand for 2026", "36.75", "30.42", "1.2×"],
       ["B7 customer prefix search", "0.79", "0.51", "1.5×"],
       ["BX1 join: revenue by customer city", "94.84", "89.27", "1.1×"]],
      widths=[7.0, 4.0, 4.0, 2.4])

P("The selective queries improved substantially. The monthly aggregate B2 went from 11.76 "
  "ms to 1.32 ms (8.9 times faster) because the covering index on sales allows the query "
  "to be answered from 970 index entries instead of scanning 21,100 rows; the listing of "
  "the latest ten sales B3 improved by a factor of 14.5 because the backward index scan "
  "replaces a full scan and a filesort. The shipment count B4 and the payment window B5 "
  "improved by factors of 6.9 and 2.7. The join B6 improved by only 1.2 times, because "
  "the index reduces the number of sales rows but the query still performs one product "
  "lookup per sales row and builds a temporary table for the grouping. The queries B1 and "
  "BX1 did not change: in B1 the optimizer already used the brand prefix of the composite "
  "unique key instead of the dedicated index, and in BX1 the date predicate matches every "
  "row, so a full scan is the correct plan.")

P("The handler counters confirm the explanation. Without indexes, the full-scan counter "
  "Handler_read_rnd_next is about 21,100 for B2 to B6 and BX1, and zero for B1. With "
  "indexes it falls to zero for B2, B3, B4 and B5 and to 7 for B6, while Handler_read_next "
  "— the number of index entries read — is 970 for B2, 1,077 for B4 and 2,064 for B5. The "
  "number of rows touched, rather than the wall-clock time alone, is the most reliable "
  "indicator at this scale, because a difference of a few tenths of a millisecond is close "
  "to the noise of the client-side timer.")

H2("9.3 Query Plan Analysis")

P("The EXPLAIN plans of Table 9 show how the access path changes. A type of ALL means a "
  "full table scan, ref a lookup through an index, range a range scan on an index and "
  "index a scan of the whole index, which is used when the query can be answered from the "
  "index alone. The Extra column reports Using index when the index covers the query, "
  "Using index condition when the storage engine filters rows before reading the full "
  "record, Using temporary when a temporary table is needed for grouping, and Using "
  "filesort when the result must be sorted.")
TABLE("Table 9: EXPLAIN plans before and after adding the secondary indexes",
      ["Query", "Plan without indexes", "Plan with indexes"],
      [["B2", "ALL, 21,276 rows, Using where", "range idx_sales_covering, 970 rows, Using index"],
       ["B3", "ALL, 21,276 rows, Using filesort", "index idx_sales_covering, 10 rows, backward index scan"],
       ["B4", "ALL, 21,247 rows, Using where", "ref idx_shipments_status, 1,077 rows, Using index"],
       ["B5", "ALL, 22,064 rows, Using where", "range idx_payments_status_date, 2,064 rows"],
       ["B6", "ALL, 21,276 rows, Using temporary", "range idx_sales_covering, 10,638 rows, Using temporary"],
       ["B7", "ALL, 800 rows, Using where", "range idx_customers_name, 27 rows, Using index"],
       ["B1", "ref uq_products_config, 32 rows", "ref uq_products_config, 32 rows (unchanged)"],
       ["BX1", "ALL, 21,276 rows, Using temporary", "ALL, 21,276 rows (unchanged)"]],
      widths=[1.6, 6.6, 8.0])

P("The covering index idx_sales_covering (sale_date, product_id, quantity, selling_price) "
  "is the most useful index of the schema: B2, B3 and B6 are all answered from it without "
  "reading the table rows, and the rows examined fall from about 21,000 to 970 and 10,638 "
  "respectively. The index on the shipping status has a low cardinality of four values, "
  "but the query that uses it is the dashboard count of shipments in transit, and the "
  "index reduces the rows read from 21,100 to 1,077 because the status value is common "
  "enough to avoid a full scan but selective enough to use an index.")

P("The B5 query illustrates a case where an index can be harmful. The index on the "
  "payment status alone has a selective value for Pending but a very unselective value "
  "for Paid, and in the first version of the schema the optimizer chose it for the query "
  "that filters status and date, scanning about 10,300 index entries and fetching the "
  "rows, which made the query slower than the 14.72 ms full scan. Replacing the "
  "single-column index with the composite index idx_payments_status_date "
  "(payment_status, payment_date) lets the optimizer use the equality on the first column "
  "and the range on the second, and the query now runs in 5.39 ms, 2.7 times faster than "
  "the full scan.")

H2("9.4 Query Optimization")

P("Two further optimizations were measured with the indexes present. The first is the "
  "rewriting of a predicate. The expression DATE_FORMAT(sale_date, '%Y-%m') = '2026-06' "
  "applies a function to the indexed column, so MySQL cannot use the index for a range "
  "scan and scans all 21,276 index entries, taking 8.01 ms. The equivalent predicate "
  "sale_date >= '2026-06-01' AND sale_date < '2026-07-01' is sargable, produces a range "
  "scan of 970 entries and runs in 0.68 ms, 11.7 times faster, with exactly the same "
  "result. This is the most important practical lesson of the benchmark: an index is "
  "useless if the predicate prevents its use.")

P("The second experiment compared a correlated scalar subquery with an explicit LEFT JOIN "
  "and GROUP BY for the revenue per customer. Both formulations touched the same number "
  "of index entries (801 key look-ups and 21,900 index entries) and the plan of the "
  "subquery was rewritten by MySQL 8 into the same join-with-grouping plan; the medians "
  "of 40.73 ms and 27.35 ms differ within the run-to-run variance observed for "
  "aggregation-heavy queries, and the remaining cost is the grouping of 21,900 rows, not "
  "the subquery. The experiment shows that a rewrite must be verified with EXPLAIN "
  "instead of being assumed to help. Table 10 summarises both experiments.")
TABLE("Table 10: Query-optimization experiments",
      ["Experiment", "Formulation", "Median (ms)", "Plan"],
      [["B8a", "DATE_FORMAT(sale_date, '%Y-%m') = '2026-06'", "8.01", "index, 21,276 entries"],
       ["B8b", "sale_date >= '2026-06-01' AND sale_date < '2026-07-01'", "0.68", "range, 970 entries"],
       ["B9a", "correlated scalar subquery per customer", "40.73", "join + group, 801 look-ups"],
       ["B9b", "LEFT JOIN + GROUP BY", "27.35", "join + group, 801 look-ups"]],
      widths=[1.8, 8.2, 2.6, 3.6])

H2("9.5 Limitations of the Measurement")

P("The conclusions must be read with the limitations of the experiment in mind. The "
  "dataset is small: 45,324 rows fit in the buffer pool, so the measurements show the CPU "
  "cost of row access and aggregation and do not include disk I/O, which dominates real "
  "workloads. The client-side timer has a resolution of a few tenths of a millisecond and "
  "is affected by Python and socket overhead; for this reason the handler counters were "
  "used to confirm how many rows were really touched, and differences below about twenty "
  "percent of the runtime are not treated as significant. The benchmark runs a single "
  "session and measures neither lock contention nor the cost of the indexes on INSERT and "
  "UPDATE. Finally, the without_indexes configuration is not a production state, because "
  "InnoDB keeps the foreign-key indexes: the comparison isolates the effect of the "
  "fourteen additional secondary indexes. The absolute times are therefore small, but the "
  "relative effects and the query plans are representative, and they would be larger at "
  "a realistic data volume.")

# ============================== 10 Conclusions =============================

H1("10 Conclusions")

P("This project designed, implemented and evaluated a relational database for a laptop "
  "inventory and sales company. The requirements analysis identified eight entities — "
  "suppliers, products, inventory, purchases, customers, sales, payments and shipments — "
  "and the relationships between them; the conceptual model was translated into a "
  "relational schema in third normal form and Boyce-Codd normal form, with eight foreign "
  "keys, six unique constraints, fifteen check constraints and enumerated domains to "
  "enforce the business rules. Three SQL views implement the required features: the "
  "low-stock alert returns the fourteen products below their reorder threshold, the "
  "warranty view classifies the products into active, expiring-soon and expired "
  "warranties, and the sales and profit view computes revenue, cost of goods and gross "
  "profit, which amount to 32,278,999.24 USD of revenue and 3,294,593.31 USD of gross "
  "profit on the sample data.")

P("The implementation was verified by an automated test suite that rebuilds the database "
  "from the SQL scripts, checks the eight tables, three views and eight foreign keys, "
  "verifies the consistency of the data (inventory equals purchases minus sales for every "
  "product, every sale has a payment and a shipment, no sale is below its cost) and runs "
  "eleven negative tests. All 28 checks pass. The tests confirmed that the constraints "
  "reject invalid references, negative prices, impossible warranty dates, duplicate "
  "configurations, invalid enumeration values, payments that refer to a sale and a "
  "purchase at the same time, and deletion of master data that is still referenced.")

P("The performance analysis produced the most interesting lessons. The secondary indexes "
  "reduced the execution time of the selective reporting queries by a factor of 2.7 to "
  "14.5 and, above all, reduced the number of rows examined from about 21,100 to between "
  "970 and 2,100. The covering index on the sales table is the most valuable single "
  "index of the schema, because three of the eight benchmark queries can be answered from "
  "it alone. The experiment also showed the limits of indexing: an index on a "
  "low-selectivity column can make the optimizer choose a worse plan, as happened with "
  "the first version of the payment index, which had to be replaced by a composite index; "
  "an index is not used when a composite unique key already covers the predicate; and no "
  "index helps a non-selective aggregate such as the city report. Rewriting the predicate "
  "of the month filter into a sargable range predicate was as effective as adding an "
  "index (11.7 times faster), while the manual rewriting of a correlated subquery into a "
  "join brought no structural gain because MySQL 8 decorrelates the subquery by itself.")

P("The project has limitations that suggest the next steps. A purchase and a sale "
  "currently contain one product each; supporting multi-line documents would require "
  "splitting purchases and sales into a header and a line table, a change that the "
  "normalized design makes straightforward. The profit calculation uses the reference "
  "purchase price of the product rather than the actual cost of the lot that was sold, so "
  "a weighted-average cost or a FIFO calculation would make the margin more accurate. The "
  "dataset is small and fits in memory, and the measurements should be repeated on a "
  "larger dataset, with a cold buffer pool and a concurrent workload, to confirm the "
  "relative gains. Finally, a production version would add users and roles to control "
  "access to the finance data. None of these extensions changes the design; they build "
  "on it. The project thus reached its objective: a complete, tested and documented "
  "MySQL database, with a normalized schema, SQL implementations of all required "
  "features and a performance analysis based on real measurements.")

# =============================== 11 References =============================

H1("11 References")

REFERENCES = [
    "Abadi, D., Agrawal, R., Ailamaki, A., et al. (2013). The Beckman Report on Database Research. SIGMOD Record, 42(3), 61–70.",
    "Chen, P. P.-S. (1976). The Entity-Relationship Model — Toward a Unified View of Data. ACM Transactions on Database Systems, 1(1), 9–36.",
    "Codd, E. F. (1970). A Relational Model of Data for Large Shared Data Banks. Communications of the ACM, 13(6), 377–387.",
    "Corbett, J. C., Dean, J., Epstein, M., et al. (2013). Spanner: Google's Globally Distributed Database. ACM Transactions on Computer Systems, 31(3), Article 8.",
    "Date, C. J. (2004). An Introduction to Database Systems (8th ed.). Addison-Wesley.",
    "DeCandia, G., Hastorun, D., Jampani, M., et al. (2007). Dynamo: Amazon's Highly Available Key-Value Store. Proceedings of the 21st ACM Symposium on Operating Systems Principles (SOSP), 205–220.",
    "Elmasri, R., & Navathe, S. B. (2016). Fundamentals of Database Systems (7th ed.). Pearson.",
    "Kersten, T., Leis, V., Kemper, A., Neumann, T., Pavlo, A., & Boncz, P. (2018). Everything You Always Wanted to Know About Compiled and Vectorized Queries But Were Afraid to Ask. Proceedings of the VLDB Endowment, 11(13), 2209–2222.",
    "Malkov, Y. A., & Yashunin, D. A. (2020). Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs. IEEE Transactions on Pattern Analysis and Machine Intelligence, 42(4), 824–836.",
    "Neumann, T. (2011). Efficiently Compiling Efficient Query Plans for Modern Hardware. Proceedings of the VLDB Endowment, 4(9), 539–550.",
    "Oracle Corporation (2024). MySQL 8.0 Reference Manual. https://dev.mysql.com/doc/refman/8.0/en/",
    "Oracle Corporation (2024). MySQL 8.0 Reference Manual, Chapter 10: Optimization. https://dev.mysql.com/doc/refman/8.0/en/optimization.html",
    "Oracle Corporation (2024). MySQL 8.0 Reference Manual, Section 15.1: InnoDB Storage Engine. https://dev.mysql.com/doc/refman/8.0/en/innodb-storage-engine.html",
    "Pan, J. J., Wang, J., & Li, G. (2023). Survey of Vector Database Management Systems. arXiv:2310.14021.",
    "Pavlo, A., Angulo, G., Arulraj, J., et al. (2017). Self-Driving Database Management Systems. Proceedings of the 8th Biennial Conference on Innovative Data Systems Research (CIDR).",
    "Silberschatz, A., Korth, H. F., & Sudarshan, S. (2020). Database System Concepts (7th ed.). McGraw-Hill.",
    "Stonebraker, M., Abadi, D. J., Batkin, A., et al. (2005). C-Store: A Column-oriented DBMS. Proceedings of the 31st International Conference on Very Large Data Bases (VLDB), 553–564.",
    "Stonebraker, M., & Hellerstein, J. M. (2005). What Goes Around Comes Around. In Readings in Database Systems (4th ed., pp. 2–41). MIT Press.",
]


# ---------------------------------------------------------------------------
# document assembly
# ---------------------------------------------------------------------------

def _outline_items():
    items = []
    for kind, payload in SECTIONS:
        if kind == "h1":
            items.append((0, payload))
        elif kind == "h2":
            items.append((1, payload))
    return [(lvl, text) for lvl, text in items]


# The references must appear after the "11 References" heading.  To keep the
# document flow simple they are inserted as the last block of SECTIONS when the
# module is imported, after the heading has been appended.
for _ref in REFERENCES:
    SECTIONS.append(("ref", _ref))

def build(path, toc=None):
    doc = Document()
    cp = doc.core_properties
    cp.author = "Houssam Rekibi"
    cp.last_modified_by = "Houssam Rekibi"
    cp.title = TITLE
    cp.subject = "Database Fundamentals & Systems - Course Report"
    cp.keywords = KEYWORDS
    cp.category = "Course Report"
    cp.comments = ""
    cp.created = datetime(2026, 12, 18, 9, 0, 0)
    cp.modified = datetime(2026, 12, 18, 9, 0, 0)
    cp.revision = 1
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(12)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.line_spacing = 1.25
    normal.paragraph_format.space_after = Pt(6)

    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.left_margin = Inches(1.25)
    sec.right_margin = Inches(1.25)
    sec.top_margin = Inches(1.0)
    sec.bottom_margin = Inches(1.0)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(100)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.25
    _set_run(p.add_run("Database Fundamentals & Systems"), size=26, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(30)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.25
    _set_run(p.add_run("Course Report"), size=36, bold=True)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(56)
    p.paragraph_format.space_after = Pt(0)

    cover_fields = [
        ("Title", TITLE),
        ("School", "School of Computer and Software"),
        ("Major", "Computer Science and Technology"),
        ("Name", "Houssam Rekibi; Hossain Md Monour"),
        ("Student ID", "202453080096; 202453080099"),
        ("Tutor", "谈玲 Ling Tan"),
    ]
    for label, value in cover_fields:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(1.4)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(10)
        p.paragraph_format.line_spacing = 1.25
        _set_run(p.add_run(f"{label}："), size=16)
        _set_run(p.add_run(value), size=16)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(40)
    p.paragraph_format.line_spacing = 1.25
    _set_run(p.add_run("2026 年 12 月 18 日"), size=16)

    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    sec2.page_width = Cm(21.0)
    sec2.page_height = Cm(29.7)
    sec2.left_margin = Inches(1.25)
    sec2.right_margin = Inches(1.25)
    sec2.top_margin = Inches(1.0)
    sec2.bottom_margin = Inches(1.0)
    sec2.footer.is_linked_to_previous = False
    _page_number_footer(sec2)
    _page_number_start(sec2, 1)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(18)
    _set_run(p.add_run("Outline"), size=18, bold=True)

    for lvl, text in _outline_items():
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing = 1.0
        pf.space_before = Pt(5 if lvl == 0 else 0)
        pf.space_after = Pt(0)
        pf.left_indent = Cm(0 if lvl == 0 else 0.8)
        pf.first_line_indent = Cm(0)
        pf.tab_stops.add_tab_stop(Inches(5.65), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        page = str((toc or {}).get(text, "0"))
        run = p.add_run(text)
        _set_run(run, size=11 if lvl == 0 else 10.5, bold=(lvl == 0))
        run2 = p.add_run("\t" + page)
        _set_run(run2, size=11 if lvl == 0 else 10.5, bold=(lvl == 0))

    doc.add_page_break()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    _set_run(p.add_run(TITLE), size=16, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    _set_run(p.add_run(AUTHORS), size=12)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(14)
    _set_run(p.add_run(AFFILIATION), size=9)

    add_shaded(doc, "Abstract: ", ABSTRACT, size=11)
    add_shaded(doc, "Keywords: ", KEYWORDS, size=11)

    doc.add_page_break()

    for kind, payload in SECTIONS:
        if kind == "h1":
            add_heading(doc, payload, 1)
        elif kind == "h2":
            add_heading(doc, payload, 2)
        elif kind == "h3":
            add_heading(doc, payload, 3)
        elif kind == "p":
            add_body(doc, payload)
        elif kind == "code":
            add_code(doc, payload)
        elif kind == "bullets":
            add_bullets(doc, payload)
        elif kind == "table":
            caption, headers, rows, widths = payload
            add_table(doc, caption, headers, rows, widths)
        elif kind == "figure":
            img, caption, width = payload
            add_figure(doc, img, caption, width)
        elif kind == "ref":
            add_reference(doc, payload)
        else:
            raise ValueError(kind)

    doc.save(path)


# ---------------------------------------------------------------------------
# PDF rendering + table of contents page numbers
# ---------------------------------------------------------------------------

def to_pdf(docx_path, outdir):
    subprocess.run(["/snap/bin/libreoffice", "--headless", "--convert-to", "pdf",
                    "--outdir", outdir, docx_path], check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)


def scan_pdf(pdf_path, items, body_start_pdf_page=4):
    """Return {heading: printed page number} by searching the PDF text."""
    txt = subprocess.run(["pdftotext", "-layout", pdf_path, "-"],
                         check=True, stdout=subprocess.PIPE).stdout.decode("utf-8", "replace")
    pages = txt.split("\f")
    result = {}
    for heading in items:
        needle = " ".join(heading.split())
        found = None
        for idx, page_text in enumerate(pages, start=1):
            if idx < body_start_pdf_page:
                continue
            flat = " ".join(page_text.split())
            if needle in flat:
                found = idx - 1          # cover page has no printed number
                break
        result[heading] = found if found is not None else 0
    return result


def count_words(path):
    import zipfile
    import re as _re
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    text = _re.sub(r"<[^>]+>", " ", xml)
    return len(text.split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--toc", default=None, help="json file with heading -> page")
    ap.add_argument("--pdf", action="store_true")
    ap.add_argument("--scan", action="store_true",
                    help="scan the produced PDF and print heading page numbers")
    ap.add_argument("--out", default="report/course_report.docx")
    args = ap.parse_args()

    toc = json.load(open(args.toc, encoding="utf-8")) if args.toc else None
    build(args.out, toc)
    print("wrote", args.out, "words:", count_words(args.out))

    if args.pdf:
        to_pdf(args.out, os.path.dirname(args.out) or ".")
        print("wrote", args.out.replace(".docx", ".pdf"))

    if args.scan:
        pdf = args.out.replace(".docx", ".pdf")
        items = [t for (lvl, t) in _outline_items()]
        pages = scan_pdf(pdf, items)
        print(json.dumps(pages, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
