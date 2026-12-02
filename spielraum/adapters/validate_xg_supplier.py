"""Compare proposed suppliers with reviewed xG; never import or enable them."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import urllib.request
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal, ROUND_HALF_UP

from spielraum.artifacts import write_json_atomic
from spielraum.config import Settings
from spielraum.providers.openligadb import slug_for_team


SUPPLIERS = {
    "football-data": "https://www.football-data.co.uk/mmz4281/2627/D1.csv",
    "xgtables-sportmonks": "https://www.xgtables.io/data/v1/bundesliga/2026/fixtures.csv",
}
ALIASES = {"FC Union Berlin": "1. FC Union Berlin", "FSV Mainz 05": "1. FSV Mainz 05"}


def parse_supplier(raw: bytes, supplier: str) -> list[dict]:
    rows = []
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if supplier == "football-data":
            home, away = row["HomeTeam"], row["AwayTeam"]
            date = datetime.strptime(row["Date"], "%d/%m/%Y").date().isoformat()
            goals = (row["FTHG"], row["FTAG"])
            values = (row["HxG"], row["AxG"])
        elif supplier == "xgtables-sportmonks":
            if row["status"] != "full_time":
                continue
            home, away, date = row["home"], row["away"], row["date"]
            goals = (row["home_goals"], row["away_goals"])
            values = (row["home_xg"], row["away_xg"])
        else:
            raise ValueError(f"Unsupported supplier: {supplier}")
        if not all(value.strip() for value in (*goals, *values)):
            continue  # Missing observations never become zero.
        values = tuple(float(value) for value in values)
        if any(not math.isfinite(value) or value < 0 for value in values):
            raise ValueError("Invalid supplier xG")
        rows.append({"home": slug_for_team(ALIASES.get(home, home)),
                     "away": slug_for_team(ALIASES.get(away, away)), "date": date,
                     "goals": tuple(int(value) for value in goals), "xg": values})
    return rows


def _rounded(value: float) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def compare_supplier(rows: list[dict], references: list[dict]) -> dict:
    lookup = {}
    for row in rows:
        key = (row["home"], row["away"], row["date"])
        if key in lookup:
            raise ValueError(f"Duplicate supplier fixture: {key}")
        lookup[key] = row
    grouped = defaultdict(list)
    missing, conflicts = [], []
    for ref in references:
        row = lookup.get((ref["home"], ref["away"], ref["kickoff_utc"][:10]))
        if row is None:
            missing.append(ref["fixture_id"])
            continue
        if row["goals"] != (ref["home_goals"], ref["away_goals"]):
            conflicts.append(ref["fixture_id"])
            continue
        expected = (ref["home_xg"], ref["away_xg"])
        if any(not math.isfinite(float(x)) or float(x) < 0 for x in (*row["xg"], *expected)):
            raise ValueError("Invalid comparison xG")
        differences = [abs(float(a) - float(b)) for a, b in zip(row["xg"], expected)]
        grouped[ref["source"]].append({"fixture": ref["fixture_id"], "supplier": row["xg"],
            "reference": expected, "matches_at_2dp": all(_rounded(a) == _rounded(b) for a, b in zip(row["xg"], expected)),
            "differences": differences})
    comparisons = {source: {"fixtures_compared": len(games),
        "matching_pairs": sum(game["matches_at_2dp"] for game in games),
        "max_absolute_difference": max(max(game["differences"]) for game in games),
        "mean_absolute_difference": sum(sum(game["differences"]) for game in games) / (2 * len(games)),
        "fixtures": games} for source, games in grouped.items()}
    return {"matches_existing_values": bool(references) and not missing and not conflicts
                and sum(group["matching_pairs"] for group in comparisons.values()) == len(references),
            "missing_fixtures": missing, "score_conflicts": conflicts, "comparisons": comparisons,
            "fallback_enabled": False,
            "comparison_precision": "Two decimals, ROUND_HALF_UP; both teams must match. This command never enables a supplier."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--supplier", choices=SUPPLIERS, required=True)
    args = parser.parse_args()
    settings = Settings.from_env()
    reference = json.loads((settings.data_dir / "cache/verified-xg-2026-27.json").read_text())
    if reference.get("format") != 1 or reference.get("season") != "2026/27":
        raise ValueError("Unexpected reference season or format")
    url = SUPPLIERS[args.supplier]
    raw = urllib.request.urlopen(url, timeout=30).read()
    digest = hashlib.sha256(raw).hexdigest()
    report = {"supplier": args.supplier, "url": url, "retrieved_at": datetime.now(UTC).isoformat(),
              "csv_sha256": digest, **compare_supplier(parse_supplier(raw, args.supplier), reference["records"])}
    evidence = settings.data_dir / "cache/xg-supplier-validation" / f"{args.supplier}-{digest}.csv"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_bytes(raw)
    path = settings.data_dir / "backups" / f"xg-validation-{args.supplier}-20261202.json"
    write_json_atomic(path, report)
    print(json.dumps({"report": str(path), **{key: value for key, value in report.items() if key != "comparisons"},
        "comparisons": {source: {key: value for key, value in group.items() if key != "fixtures"}
                        for source, group in report["comparisons"].items()}}, ensure_ascii=False))
    raise SystemExit(0 if report["matches_existing_values"] else 2)


if __name__ == "__main__":
    main()
