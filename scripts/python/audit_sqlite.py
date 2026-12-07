"""Profile one SQLite table in a read transaction. Requires Python 3.11+."""

import argparse
import hashlib
import math
import re
import sqlite3
import struct
import sys
import tempfile
import unicodedata
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path
import json


def affinity(declaration: str) -> str:
    """Apply SQLite's ordered type-affinity rules."""
    name = declaration.upper()
    if "INT" in name:
        return "integer"
    if any(token in name for token in ("CHAR", "CLOB", "TEXT")):
        return "text"
    if not name or "BLOB" in name:
        return "blob"
    if any(token in name for token in ("REAL", "FLOA", "DOUB")):
        return "real"
    return "numeric"


def text_kind(value: str) -> str:
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}.*", value):
        try:
            datetime.fromisoformat(value)
            return "iso_date_or_datetime"
        except ValueError:
            pass
    if re.fullmatch(r"[+-]?[0-9]+", value):
        return "integer_string"
    if re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value):
        return "decimal_string"
    return "other_text"


STORAGE = {type(None): "null", int: "integer", float: "real", str: "text", bytes: "blob"}


class Column:
    def __init__(self, declaration: str, strict: bool):
        self.declaration = declaration
        self.affinity = "any" if strict and declaration.upper() == "ANY" else affinity(declaration)
        self.storage = Counter()
        self.patterns = Counter()
        self.blank = self.suspect = self.chars = self.integral = self.float32 = self.nonfinite = 0
        self.minimum = self.maximum = None

    def observe(self, value: object) -> None:
        self.storage[STORAGE[type(value)]] += 1
        if isinstance(value, str):
            cleaned = value.strip()
            self.patterns[text_kind(cleaned)] += 1
            self.blank += not cleaned
            # Malformed UTF-8, replacement glyphs and common mojibake sequences.
            self.suspect += bool(re.search(r"[\udc80-\udcff\ufffd]|Ã[\x80-\xbf]|Â[\x80-\xbf]|â€", value))
            length = len(value)
            self.chars += length
            self.minimum = length if self.minimum is None else min(self.minimum, length)
            self.maximum = length if self.maximum is None else max(self.maximum, length)
        elif isinstance(value, float):
            if not math.isfinite(value):
                self.nonfinite += 1
            else:
                self.integral += value.is_integer()
                try:
                    self.float32 += struct.unpack("!f", struct.pack("!f", value))[0] == value
                except OverflowError:
                    pass  # Outside the float32 range, hence not exactly representable.

    def report(self, rows: int, distinct: int) -> dict:
        compatible = {"integer": {"integer"}, "real": {"integer", "real"},
                      "numeric": {"integer", "real"}, "text": {"text"},
                      "blob": set(STORAGE.values()), "any": set(STORAGE.values())}
        texts = self.storage["text"]
        return {
            "declared": self.declaration, "affinity": self.affinity, "storage": dict(self.storage),
            "outside_affinity": sum(n for k, n in self.storage.items()
                                    if k != "null" and k not in compatible[self.affinity]),
            "null_rate": self.storage["null"] / rows if rows else None,
            "distinct_non_null": distinct, "blank_text": self.blank, "suspect_encoding": self.suspect,
            "text_patterns": dict(self.patterns),
            "text_chars": {"min": self.minimum, "mean": self.chars / texts if texts else None,
                           "max": self.maximum},
            "integral_real": self.integral, "exact_float32_real": self.float32,
            "nonfinite_real": self.nonfinite,
        }


def digest(value: object) -> bytes:
    # repr is type-sensitive and unambiguous for these SQLite scalars and tuples.
    return hashlib.sha256(repr(value).encode("utf-8", "backslashreplace")).digest()


def normalized(value: object) -> object:
    if isinstance(value, str):
        return " ".join(unicodedata.normalize("NFKC", value).casefold().split())
    return value


def profile(source: sqlite3.Connection, scratch: sqlite3.Connection, table: str,
            match: list[str]) -> dict:
    source.execute("BEGIN")
    schema = source.execute("SELECT sql FROM sqlite_schema WHERE type='table' AND name=?",
                            (table,)).fetchone()
    if not schema:
        raise ValueError(f"Table introuvable : {table}")
    info = source.execute("SELECT name,type,hidden FROM pragma_table_xinfo(?)", (table,)).fetchall()
    strict, = source.execute(
        "SELECT strict FROM pragma_table_list WHERE schema='main' AND name=?", (table,)
    ).fetchone()
    columns = {name: Column(kind, strict) for name, kind, hidden in info if hidden != 1}
    names = list(columns)
    if len(set(match)) != len(match) or set(match) - columns.keys():
        raise ValueError("Les colonnes de rapprochement doivent exister et être distinctes.")
    positions = [names.index(name) for name in match] if match else list(range(len(names)))

    # A disk-backed unique index bounds Python memory independently of row count.
    scratch.execute("CREATE TABLE seen (bucket INTEGER, h BLOB, PRIMARY KEY(bucket,h)) WITHOUT ROWID")
    def remember(bucket: int, data: object) -> bool:
        return bool(scratch.execute("INSERT OR IGNORE INTO seen VALUES (?,?)",
                                    (bucket, digest(data))).rowcount)

    rows = duplicates = near = max_row = total_memory = 0
    distinct = [0] * len(names)
    quoted = '"' + table.replace('"', '""') + '"'
    for row in source.execute(f"SELECT * FROM main.{quoted}"):
        rows += 1
        size = sys.getsizeof(row) + sum(map(sys.getsizeof, row))
        total_memory += size
        max_row = max(max_row, size)
        exact_new = remember(-1, row)
        duplicates += not exact_new
        key = tuple(normalized(row[i]) for i in positions)
        if exact_new and any(v is not None and v != "" for v in key):
            near += not remember(-2, key)
        for i, (column, value) in enumerate(zip(columns.values(), row, strict=True)):
            column.observe(value)
            if value is not None:
                distinct[i] += remember(i, value)
    return {
        "table": table, "schema_sql": schema[0], "rows": rows, "exact_duplicate_excess": duplicates,
        "near_duplicate_excess_excluding_exact": near, "match_columns": [names[i] for i in positions],
        "logical_database_bytes": source.execute("PRAGMA page_count").fetchone()[0]
        * source.execute("PRAGMA page_size").fetchone()[0],
        "estimated_decoded_row_bytes_sum": total_memory, "largest_decoded_row_bytes": max_row,
        "indexes": [r[0] for r in source.execute("SELECT name FROM pragma_index_list(?)", (table,))],
        "columns": {name: columns[name].report(rows, distinct[i]) for i, name in enumerate(names)},
    }


def audit(path: Path, table: str, match: list[str]) -> dict:
    uri = path.resolve(strict=True).as_uri() + "?mode=ro"
    with tempfile.TemporaryDirectory() as tmp, closing(sqlite3.connect(uri, uri=True)) as source, \
            closing(sqlite3.connect(Path(tmp) / "profile.db")) as scratch:
        source.execute("PRAGMA trusted_schema=OFF")
        source.text_factory = lambda data: data.decode("utf-8", errors="surrogateescape")
        return profile(source, scratch, table, match)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit SQLite en lecture seule, rapport JSON sur stdout.")
    parser.add_argument("database", type=Path)
    parser.add_argument("table")
    parser.add_argument("--match", nargs="+", default=[], help="Colonnes de détection des quasi-doublons")
    args = parser.parse_args()
    try:
        report = audit(args.database, args.table, args.match)
        print(json.dumps(report, indent=2, allow_nan=False))
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"Audit impossible : {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
