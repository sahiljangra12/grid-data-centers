"""Parse PJM Load Forecast Report tables E-1 (annual net energy, GWh), B-1 (summer peak, MW)
and B-9 (adjustments to summer peak, MW) for every January vintage 2019-2026.

Vintages 2019-2024 come from the page text in forecast/pages/ (written by fetch.py);
2025-2026 come from PJM's own Excel tables in forecast/raw/. Output:
forecast/data/pjm_forecasts.csv with one row per (vintage, table, zone, target_year).

Run:  python forecast/parse_tables.py
"""
from __future__ import annotations

import re
from pathlib import Path

import openpyxl
import pandas as pd

HERE = Path(__file__).resolve().parent
PAGES, RAW, DATA = HERE / "pages", HERE / "raw", HERE / "data"
TABLES = ("E-1", "B-1", "B-9")
NUM = re.compile(r"^-?\(?[\d,]+(\.\d+)?\)?$")
YEAR = re.compile(r"^(19|20)\d\d$")


def undouble(line: str) -> str:
    """'TTaabbllee BB--11' -> 'Table B-1' (bold text extracted twice by pdfplumber)."""
    s = line.replace(" ", "")
    if len(s) >= 6 and len(s) % 2 == 0 and all(s[i] == s[i + 1] for i in range(0, len(s), 2)):
        return "".join(ch for i, ch in enumerate(line) if i % 2 == 0 or ch == " ").replace("  ", " ")
    return line


def is_year_header(years: list[int]) -> bool:
    """Forecast-year headers run consecutively (a base year may repeat for metered/unrestricted).
    This keeps a row of peak values such as 2,050 2,061 ... from being read as a header."""
    u = sorted(set(years))
    return len(u) >= 6 and u == list(range(u[0], u[0] + len(u))) and years == sorted(years)


def to_num(tok: str) -> float:
    neg = tok.startswith("(") and tok.endswith(")")
    v = float(tok.strip("()").replace(",", ""))
    return -v if neg else v


def page_table(lines: list[str]) -> str | None:
    for ln in lines[:4]:
        m = re.match(r"^Table ([A-Z]-\d+)\b", undouble(ln).strip(), re.I)
        if m and m.group(1).upper() in TABLES:
            return m.group(1).upper()
    return None


def parse_page(lines: list[str], vintage: int) -> list[tuple[str, int, float]]:
    years: list[int] | None = None
    out = []
    for raw in lines:
        toks = raw.split()
        yrs = [t for t in toks if YEAR.match(t)]
        if len(yrs) >= 6 and len(yrs) >= len(toks) - 3 and is_year_header([int(y) for y in yrs]):
            years = [int(y) for y in yrs]
            continue
        if years is None or not toks:
            continue
        # A data row: a label of one or more words, then numbers (and a % growth at the end).
        i = 0
        while i < len(toks) and not NUM.match(toks[i]):
            i += 1
        label = " ".join(toks[:i]).strip()
        vals = [to_num(t) for t in toks[i:] if NUM.match(t)]
        if not label or not re.match(r"^[A-Za-z]", label) or len(vals) < len(years) - 1:
            continue
        vals = vals[: len(years)]
        # Right-align when a row is one short (blank base-year cell), else left-align.
        cols = years[len(years) - len(vals):]
        seen = {}
        for y, v in zip(cols, vals):
            seen[y] = v          # duplicated base year (metered, unrestricted): keep the last
        for y, v in seen.items():
            if y >= vintage:
                out.append((label, y, v))
    return out


def from_pages(vintage: int) -> list[dict]:
    rows = []
    folder = PAGES / f"{vintage}-load-report"
    for f in sorted(folder.glob("p*.txt")):
        lines = f.read_text().splitlines()
        t = page_table(lines)
        if t is None:
            continue
        for label, y, v in parse_page(lines, vintage):
            rows.append(dict(vintage=vintage, table=t, zone=label, target_year=y, value=v,
                             source=f"{folder.name}/{f.name}"))
    return rows


def from_xlsx(vintage: int) -> list[dict]:
    wb = openpyxl.load_workbook(RAW / f"{vintage}-load-report-tables.xlsx", read_only=True,
                                data_only=True)
    rows = []
    for t, sheet in (("E-1", "Table E1"), ("B-1", "Table B1"), ("B-9", "Table B9")):
        ycols = None
        for r in wb[sheet].iter_rows(values_only=True):
            texts = ["" if c is None else str(c).strip().replace("\xa0", "") for c in r]
            pos = {i: int(t_) for i, t_ in enumerate(texts) if YEAR.match(t_)}
            if len(pos) >= 6 and is_year_header(list(pos.values())):
                ycols = pos            # column index -> forecast year, read from the header
                continue
            if ycols is None or not texts or not re.match(r"^[A-Za-z]", texts[0]):
                continue
            got = 0
            for i, y in ycols.items():
                try:
                    v = float(texts[i].replace(",", ""))
                except (ValueError, IndexError):
                    continue
                got += 1
                if y >= vintage:
                    rows.append(dict(vintage=vintage, table=t, zone=texts[0], target_year=y,
                                     value=v, source=f"{vintage}-load-report-tables.xlsx:{sheet}"))
            if got and got < len(ycols) - 1:
                raise ValueError(f"{vintage} {sheet} {texts[0]}: only {got} of {len(ycols)} years")
    return rows


def main() -> pd.DataFrame:
    rows = []
    for v in range(2019, 2025):
        rows += from_pages(v)
    for v in (2025, 2026):
        rows += from_xlsx(v)
    df = pd.DataFrame(rows)
    df["zone"] = df["zone"].str.upper().str.replace(r"\s+", " ", regex=True).str.strip()
    df = df.drop_duplicates(subset=["vintage", "table", "zone", "target_year"], keep="first")
    DATA.mkdir(exist_ok=True)
    df.to_csv(DATA / "pjm_forecasts.csv", index=False)
    return df


if __name__ == "__main__":
    d = main()
    print(d.groupby(["vintage", "table"]).agg(zones=("zone", "nunique"),
                                               years=("target_year", "nunique")).unstack())
