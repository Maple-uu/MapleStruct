"""Read CSV and Excel (.xlsx) files with the Python standard library only.

Shared by the builder (import preview, field mapping) and the exported application (record import), so both accept the
same files and report the same problems. Formula cells use the value Excel saved with the file; a formula without a saved
value is reported instead of guessed.
"""
import csv
import datetime as dt
import io
import re
import zipfile
import xml.etree.ElementTree as ET

MAX_BYTES = 8_000_000
MAX_ROWS = 2000
MAX_COLS = 40
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "p": "http://schemas.openxmlformats.org/package/2006/relationships"}
DATE_FORMATS = set(range(14, 23)) | {27, 30, 36, 45, 46, 47, 50, 57}
TYPES = ("text", "number", "date", "time", "bool")


class TableFileError(ValueError):
    pass


def _xml(archive, name, limit=40_000_000):
    try:
        info = archive.getinfo(name)
    except KeyError:
        return None
    if info.file_size > limit:
        raise TableFileError("Worksheet too large.")
    data = archive.read(name)
    if b"<!DOCTYPE" in data[:4096].upper() or b"<!ENTITY" in data:
        raise TableFileError("Workbook contains a document type declaration.")
    return ET.fromstring(data)


def _col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _date_styles(archive):
    root = _xml(archive, "xl/styles.xml")
    if root is None:
        return set()
    custom = {}
    for f in root.findall("m:numFmts/m:numFmt", NS):
        code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", f.get("formatCode", "")).lower()
        fid = int(f.get("numFmtId"))
        if re.search(r"[yd]", code):
            custom[fid] = "date"
        elif re.search(r"[hs]", code):
            custom[fid] = "time"
        elif "m" in code:
            custom[fid] = "date"
    out = {}
    for i, xf in enumerate(root.findall("m:cellXfs/m:xf", NS)):
        fid = int(xf.get("numFmtId", "0"))
        if fid in DATE_FORMATS:
            out[i] = "time" if fid in (18, 19, 20, 21, 45, 46, 47) else "date"
        elif fid in custom:
            out[i] = custom[fid]
    return out


def _serial(value, kind, base1904):
    base = dt.datetime(1904, 1, 1) if base1904 else dt.datetime(1899, 12, 30)
    moment = base + dt.timedelta(days=float(value))
    if kind == "time":
        return moment.strftime("%H:%M")
    return moment.date().isoformat()


def sheets(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        book = _xml(archive, "xl/workbook.xml")
        if book is None:
            raise TableFileError("Not an Excel workbook (.xlsx).")
        return [s.get("name") for s in book.findall("m:sheets/m:sheet", NS)]


def read_xlsx(raw, sheet=None):
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise TableFileError("Not an Excel workbook (.xlsx). Older .xls files must be saved as .xlsx or CSV first.") from exc
    with archive:
        entries = archive.infolist()
        if len(entries) > 3000 or sum(e.file_size for e in entries) > 120_000_000:
            raise TableFileError("Workbook too large.")
        book = _xml(archive, "xl/workbook.xml")
        if book is None:
            raise TableFileError("Not an Excel workbook (.xlsx).")
        pr = book.find("m:workbookPr", NS)
        base1904 = pr is not None and pr.get("date1904") in ("1", "true")
        listed = [(s.get("name"), s.get("{%s}id" % NS["r"])) for s in book.findall("m:sheets/m:sheet", NS)]
        if not listed:
            raise TableFileError("The workbook has no worksheets.")
        names = [n for n, _ in listed]
        name = sheet if sheet in names else names[0]
        if sheet and sheet not in names:
            raise TableFileError("No worksheet named " + str(sheet))
        rels = _xml(archive, "xl/_rels/workbook.xml.rels")
        targets = {r.get("Id"): r.get("Target") for r in (rels.findall("p:Relationship", NS) if rels is not None else [])}
        target = targets.get(dict(listed)[name], "")
        path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        shared = []
        sst = _xml(archive, "xl/sharedStrings.xml")
        if sst is not None:
            shared = [_text(si) for si in sst.findall("m:si", NS)]
        styles = _date_styles(archive)
        root = _xml(archive, path)
        if root is None:
            raise TableFileError("Worksheet not found in the workbook.")
        rows, warnings, formulas = [], [], 0
        for row in root.findall("m:sheetData/m:row", NS):
            values = {}
            for c in row.findall("m:c", NS):
                ref = c.get("r")
                kind, style = c.get("t", "n"), int(c.get("s", "0"))
                v = c.find("m:v", NS)
                text = v.text if v is not None else None
                if c.find("m:f", NS) is not None:
                    formulas += 1
                    if text is None:
                        raise TableFileError(f"Cell {ref} has a formula without a saved value. Open and save the file in Excel, then try again.")
                if kind == "s":
                    value = shared[int(text)] if text is not None else ""
                elif kind == "inlineStr":
                    value = _text(c.find("m:is", NS))
                elif kind == "b":
                    value = text == "1"
                elif kind == "e":
                    raise TableFileError(f"Cell {ref} contains an error value ({text}).")
                elif kind in ("str", "d"):
                    value = text or ""
                elif text is None:
                    value = None
                else:
                    number = float(text)
                    value = _serial(number, styles[style], base1904) if style in styles else (int(number) if number.is_integer() and abs(number) < 1e15 else number)
                col = _col(ref) if ref else len(values)
                if col >= MAX_COLS:
                    raise TableFileError(f"Use at most {MAX_COLS} columns.")
                values[col] = value
            if values:
                index = int(row.get("r", len(rows) + 1)) - 1
                while len(rows) < index:
                    rows.append([])
                rows.append([values.get(i) for i in range(max(values) + 1)])
            if len(rows) > MAX_ROWS + 1:
                raise TableFileError(f"Use at most {MAX_ROWS} data rows per import.")
        if formulas:
            warnings.append(f"{formulas} formula cells use the value saved by Excel.")
        return {"kind": "xlsx", "sheets": names, "sheet": name, "rows": rows, "warnings": warnings}


def _text(node):
    """Plain or rich text of a string item; phonetic guides (rPh) are not part of the cell text."""
    if node is None:
        return ""
    plain = node.find("m:t", NS)
    if plain is not None:
        return plain.text or ""
    return "".join(t.text or "" for t in node.findall("m:r/m:t", NS))


def read_csv(raw):
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise TableFileError("Save the CSV as UTF-8.")
    sample = text[:20000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = []
    for row in csv.reader(io.StringIO(text), dialect):
        if len(row) > MAX_COLS:
            raise TableFileError(f"Use at most {MAX_COLS} columns.")
        rows.append([c if c != "" else None for c in row])
        if len(rows) > MAX_ROWS + 1:
            raise TableFileError(f"Use at most {MAX_ROWS} data rows per import.")
    return {"kind": "csv", "sheets": [], "sheet": "", "rows": rows, "warnings": []}


def read(raw, name="", sheet=None):
    """Parse a CSV or .xlsx upload into {kind, sheets, sheet, header, rows, types, warnings}."""
    if not raw:
        raise TableFileError("Empty file.")
    if len(raw) > MAX_BYTES:
        raise TableFileError("File larger than 8 MB.")
    lower = (name or "").lower()
    if raw[:2] == b"PK" or lower.endswith((".xlsx", ".xlsm")):
        out = read_xlsx(raw, sheet)
    elif raw[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" or lower.endswith(".xls"):
        raise TableFileError("Old .xls workbooks are not supported. Save as .xlsx or CSV first.")
    else:
        out = read_csv(raw)
    rows = [r for r in out["rows"] if any(v not in (None, "") for v in r)]
    if not rows:
        raise TableFileError("The sheet is empty.")
    header = [("" if v is None else str(v)).strip() for v in rows[0]]
    width = max(len(r) for r in rows)
    header += [""] * (width - len(header))
    body = [list(r) + [None] * (width - len(r)) for r in rows[1:]]
    keep = [i for i in range(width) if header[i] or any(r[i] not in (None, "") for r in body)]
    header = [header[i] or f"Column {i + 1}" for i in keep]
    body = [[r[i] for i in keep] for r in body]
    if len(set(header)) != len(header):
        raise TableFileError("Column names in the first row must be unique.")
    if not body:
        raise TableFileError("No data rows under the header row.")
    out.update(header=header, rows=body, types=[infer([r[i] for r in body]) for i in range(len(header))])
    return out


DATE_RE = re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[ T].*)?$")
TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::\d{2})?$")
TRUE, FALSE = {"true", "yes", "y", "1", "是", "对", "√"}, {"false", "no", "n", "0", "否", "错", "×"}


def infer(values):
    seen = [v for v in values if v not in (None, "")]
    if not seen:
        return "text"
    for kind in ("bool", "number", "date", "time"):
        try:
            for v in seen:
                coerce(v, kind)
            if kind == "bool" and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in seen):
                continue  # plain 0/1 numbers stay numbers
            return kind
        except ValueError:
            continue
    return "text"


def coerce(value, kind):
    """One cell as the designed column type; raises ValueError with a short reason."""
    if value is None or value == "":
        return ""
    if kind == "number":
        if isinstance(value, bool):
            raise ValueError("not a number")
        if isinstance(value, (int, float)):
            return value
        text = str(value).strip().replace(",", "").replace("，", "")
        try:
            if text.endswith("%"):
                return float(text[:-1]) / 100
            number = float(text)
        except ValueError:
            raise ValueError("not a number") from None
        if number != number or number in (float("inf"), float("-inf")):
            raise ValueError("not a number")
        return int(number) if number.is_integer() and abs(number) < 1e15 and "." not in text else number
    if kind == "date":
        if isinstance(value, (dt.date, dt.datetime)):
            return value.isoformat()[:10]
        m = DATE_RE.match(str(value).strip())
        if not m:
            raise ValueError("not a date (YYYY-MM-DD)")
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
    if kind == "time":
        m = TIME_RE.match(str(value).strip())
        if not m or int(m.group(1)) > 23:
            raise ValueError("not a time (HH:MM)")
        return f"{int(m.group(1)):02d}:{m.group(2)}"
    if kind == "bool":
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in TRUE:
            return True
        if text in FALSE:
            return False
        raise ValueError("not yes/no")
    text = str(value)
    if isinstance(value, float) and value.is_integer():
        text = str(int(value))
    if len(text) > 1000:
        raise ValueError("longer than 1000 characters")
    return text


def map_rows(parsed, mapping, columns):
    """Apply {source header: column key} to parsed rows using the designed column types.

    Returns (records, problems): problems name the spreadsheet row (header = row 1) and column of every rejected value.
    """
    types = {c["key"]: c.get("type", "text") for c in columns}
    index = {h: i for i, h in enumerate(parsed["header"])}
    pairs = [(index[h], k) for h, k in mapping.items() if k and h in index and k in types]
    if not pairs:
        raise TableFileError("Map at least one column.")
    if len({k for _, k in pairs}) != len(pairs):
        raise TableFileError("Two file columns are mapped to the same field.")
    records, problems = [], []
    for n, row in enumerate(parsed["rows"], start=2):
        item = {}
        for i, key in pairs:
            kind = types[key] if types[key] in TYPES else "text"
            try:
                item[key] = coerce(row[i], kind)
            except (ValueError, TypeError) as exc:
                problems.append({"row": n, "column": parsed["header"][i], "value": str(row[i])[:60], "error": str(exc)})
        records.append(item)
    return records, problems
