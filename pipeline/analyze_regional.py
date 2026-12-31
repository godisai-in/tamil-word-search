
#!/usr/bin/env python3
"""Analyse regional Tamil markers in data_raw/tamil.jsonl."""

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data_raw" / "tamil.jsonl"
OUT = ROOT / "out"
OUT.mkdir(exist_ok=True)

sys.path.insert(0, str(ROOT / "pipeline"))
from textnorm import norm, lang_of, usable

# Extend this list when new regional labels are discovered.
REGIONAL_PATTERNS = [
    r"\bdialect(?:al)?\b",
    r"\bregional\b",
    r"\bSri Lankan\b",
    r"\bCeylonese\b",
    r"\bJaffna\b",
    r"\bBatticaloa\b",
    r"\bIndian Tamil\b",
    r"\bTamil Nadu\b",
    r"\bKongu\b",
    r"\bMadurai\b",
    r"\bChennai\b",
    r"\bMalaysia(?:n)?\b",
    r"\bSingapore(?:an)?\b",
]

REGIONAL_RE = re.compile(
    "|".join(REGIONAL_PATTERNS), re.IGNORECASE
)

ALSO_CALLED = "(மறுவ.)"


def collect_strings(value, path=""):
    """Collect strings with their JSON field paths."""
    results = []

    if isinstance(value, str):
        results.append((path, value))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            results.extend(
                collect_strings(item, f"{path}[{i}]")
            )
    elif isinstance(value, dict):
        for key, item in value.items():
            results.extend(
                collect_strings(item, f"{path}.{key}")
            )

    return results


def is_usable_tamil(word):
    n = norm(word)
    return (
        lang_of(n) == "ta"
        and usable(n, headword=True)
    )


regional_rows = []
regional_words = set()
usable_words = set()
regional_labels = Counter()
also_called_rows = []
also_called_count = 0
total_rows = 0

with SOURCE.open(encoding="utf-8") as file:
    for line_no, line in enumerate(file, start=1):
        total_rows += 1
        data = json.loads(line)

        word = data.get("word", "")
        strings = collect_strings(data)

        # Only classify matches from metadata/gloss fields,
        # not examples or romanizations.
        matches = []

        for path, value in strings:
            if not (
                ".tags" in path
                or ".topics" in path
                or path.startswith("categories")
                or ".glosses" in path
            ):
                continue

            found = REGIONAL_RE.findall(value)
            if found:
                for label in found:
                    matches.append((path, label))
                    regional_labels[label.lower()] += 1

        if ALSO_CALLED in line:
            also_called_count += 1
            also_called_rows.append({
                "word": word,
                "line": line_no,
                "source": "data_raw/tamil.jsonl",
            })

        if matches:
            usable_word = is_usable_tamil(word)

            regional_rows.append({
                "word": word,
                "line": line_no,
                "source": "data_raw/tamil.jsonl",
                "usable": usable_word,
                "markers": "; ".join(
                    f"{path}: {label}"
                    for path, label in matches
                ),
            })

            regional_words.add(word)

            if usable_word:
                usable_words.add(word)


# Write detailed CSV.
csv_path = OUT / "regional_words.csv"

with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=[
            "word", "line", "source", "usable", "markers"
        ],
    )
    writer.writeheader()
    writer.writerows(regional_rows)


# Write summary JSON.
report = {
    "source": "data_raw/tamil.jsonl",
    "total_rows": total_rows,
    "regional_rows": len(regional_rows),
    "unique_regional_words": len(regional_words),
    "usable_regional_words": len(usable_words),
    "unusable_regional_words": (
        len(regional_words) - len(usable_words)
    ),
    "regional_labels": dict(regional_labels),
    "also_called_marker_rows": also_called_count,
    "csv_file": str(csv_path.relative_to(ROOT)),
    "samples": regional_rows[:20],
}

json_path = OUT / "regional_report.json"
json_path.write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

print(json.dumps(report, ensure_ascii=False, indent=2))
print(f"\nCSV saved to: {csv_path}")
print(f"Report saved to: {json_path}")
