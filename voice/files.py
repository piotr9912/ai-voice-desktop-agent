"""One user-selected, flat directory. Never accept paths from speech."""

import csv
import hashlib
import io
import os
import re
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

BASE = Path(__file__).resolve().parents[1]
ROOT = Path(os.getenv("ECHO_FOLDER", BASE / "demo")).expanduser().resolve()
MAX = 5_000_000


def seed():
    if "ECHO_FOLDER" in os.environ:
        if not ROOT.is_dir():
            raise ValueError("ECHO_FOLDER must exist")
        return
    if ROOT.exists():
        return
    ROOT.mkdir()
    rows = [["id", "date", "currency", "amount", "status"]]
    for i, (currency, amount, status) in enumerate(
        [
            ("EUR", "1250.00", "SETTLED"),
            ("EUR", "250.50", "PENDING"),
            ("USD", "890.00", "FAILED"),
            ("EUR", "-50.00", "SETTLED"),
            ("USD", "720.00", "SETTLED"),
        ]
    ):
        rows.append(
            [f"TR-{101 + i}", date.today().isoformat(), currency, amount, status]
        )
    with (ROOT / "transakcje.csv").open("x", encoding="utf-8", newline="") as out:
        csv.writer(out).writerows(rows)
    wb = Workbook()
    ws = wb.active
    ws.title = "Rozliczenia"
    ws.append(rows[0])
    for row in rows[1:]:
        ws.append([*row[:3], float(row[3]), row[4]])
    for c in ws[1]:
        c.font = Font(color="FFFFFF", bold=True)
        c.fill = PatternFill("solid", fgColor="21384B")
        ws.column_dimensions[c.column_letter].width = 18
    ws.freeze_panes = "A2"
    wb.save(ROOT / "raport.xlsx")
    doc = Canvas(str(ROOT / "procedura.pdf"))
    doc.setFont("Helvetica-Bold", 18)
    doc.drawString(55, 770, "Settlement review  /  Training document")
    doc.setFont("Helvetica", 12)
    for i, line in enumerate(
        [
            "Check the trade reference and settlement date before escalating.",
            "Compare the outstanding amount against the bank statement.",
            "Assign an owner to every open item before the next shift.",
        ]
    ):
        doc.drawString(55, 715 - 25 * i, line)
    doc.save()


def files():
    return sorted(
        [
            p
            for p in ROOT.iterdir()
            if p.suffix.lower() in {".pdf", ".xlsx", ".csv"}
            and not p.name.startswith((".", "~"))
            and not p.is_symlink()
            and p.is_file()
            and p.resolve().parent == ROOT
            and p.stat().st_nlink == 1
            and p.stat().st_size <= MAX
        ],
        key=lambda p: (-p.stat().st_mtime_ns, p.name),
    )


def read(name):
    for p in files():
        if p.name == name:
            with p.open("rb") as f:
                raw = f.read(MAX + 1)
            if len(raw) <= MAX:
                return raw, hashlib.sha256(raw).hexdigest()
    raise ValueError("Wybierz dostępny plik z listy.")


def sheet(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(x.file_size for x in z.infolist()) > 25_000_000:
            raise ValueError("Arkusz przekracza limit.")
    wb = load_workbook(
        io.BytesIO(raw), read_only=True, data_only=False, keep_links=False
    )
    try:
        ws = wb.worksheets[0]
        if (
            not ws.max_row
            or ws.max_row > 5001
            or not ws.max_column
            or ws.max_column > 60
        ):
            raise ValueError("Limit 5000 wierszy danych i 60 kolumn.")
        rows = iter(ws.rows)
        names = [str(c.value or "—")[:60] for c in next(rows)]
        totals = [Decimal(0) for _ in names]
        counts = [0] * len(names)
        currencies = set()
        count = empty = formulas = 0
        for row in rows:
            count += 1
            for i, c in enumerate(row):
                if c.value is None:
                    empty += 1
                elif c.data_type == "f":
                    formulas += 1
                elif type(c.value) in (float, int):
                    totals[i] += Decimal(str(c.value))
                    counts[i] += 1
                if names[i].lower() in ("currency", "waluta"):
                    currencies.add(c.value)
        out = [
            f"{ws.title} · {count} wierszy danych · {len(names)} kolumn",
            f"Puste komórki: {empty} · formuły pominięte: {formulas}",
        ]
        for name, n, total in zip(names, counts, totals):
            suffix = f" · liczby: {n}" if n else ""
            if n and len(currencies) <= 1:
                suffix += f" · suma: {total}"
            out.append(name + suffix)
        if len(currencies) > 1:
            out.append("Wiele walut. Pominięto sumy kolumn.")
        return "\n".join(out)
    finally:
        wb.close()


def report(raw, day):
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if next(rows, None) != ["id", "date", "currency", "amount", "status"]:
        raise ValueError("Niepoprawny nagłówek CSV.")
    seen = set()
    groups = {}
    count = 0
    for i, row in enumerate(rows, 2):
        if i > 10001 or len(row) != 5:
            raise ValueError(f"Błąd wiersza lub limit CSV: {i}")
        key, dt, cur, amount, state = row
        if (
            not key.strip()
            or key in seen
            or not re.fullmatch("[A-Z]{3}", cur)
            or not re.fullmatch(r"-?[0-9]{1,14}(?:\.[0-9]{1,2})?", amount)
            or state not in ("PENDING", "FAILED", "SETTLED")
            or date.fromisoformat(dt).isoformat() != dt
        ):
            raise ValueError(f"Niepoprawny lub powtórzony rekord: {i}")
        seen.add(key)
        if dt != day:
            continue
        count += 1
        g = groups.setdefault((cur, state), [0, Decimal(0)])
        g[0] += 1
        g[1] += Decimal(amount)
    return "\n".join(
        [f"{day} · transakcje: {count}"]
        + [
            f"{c} · {s} · {n} szt. · {a:,.2f}"
            for (c, s), (n, a) in sorted(groups.items())
        ]
    )


def pdf(raw):
    reader = PdfReader(io.BytesIO(raw))
    parts = []
    for i in range(min(5, len(reader.pages))):
        text = " ".join((reader.pages[i].extract_text() or "").split())
        if text:
            parts.append(f"[s. {i + 1}] " + text[:1100])
    if not parts:
        raise ValueError(
            "Brak tekstu na pierwszych pięciu stronach. OCR nie jest obsługiwany."
        )
    return parts
