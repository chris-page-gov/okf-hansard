"""Check the retrieval answer key against an existing capture of Parliament's API responses."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from contribution_context import EXCERPT, official
from model import plain, read_sittings
from probe_retrieval import CASES, digest, require

REVIEWED = Path(__file__).resolve().parents[1] / "evaluation/runs/2026-11-28/reviewed-replies-output.json"


def audit(capture, cases, reviewed):
    dates = {case["query"]["date"] for case in cases["cases"]}
    start, end = "2026-11-23", "2026-11-25"
    manifest = json.loads((capture / "manifest.json").read_bytes())
    sittings = [s for s in manifest["sittings"] if s["date"] in dates or start <= s["date"] <= end]
    parts, records, _, _ = read_sittings(capture, {"sittings": sittings}, min(dates), max(dates))
    ledger = {e["@id"]: e for e in reviewed}
    verified = []
    for case in cases["cases"]:
        expected, primary = case["expected"], case["primary"]
        row = records[expected["route_id"]]
        text = row["text"]
        excerpt = text[:EXCERPT].rstrip() + " …" if len(text) > EXCERPT else text
        question = case["query"]
        source = {"api": row["capture"]["url"], "capture_sha256": row["capture"]["sha256"],
                  "field": row["pointer"] + "/Value", "member_id": row["member"],
                  "source_item_id": row["source_item_id"]}
        attribution = plain(row["attributed_to"]) or "Speaker unlabelled"
        require(source == primary and row["day"] == question["date"] and
                parts[row["part"]]["title"] == question["debate"] and
                question["speaker"].casefold() in attribution.casefold() and
                question["cue"].casefold() in excerpt.casefold() and
                expected["source_value_sha256"] == row["value_sha256"] and
                expected["excerpt_sha256"] == digest(excerpt.encode()) and
                expected["official_url"] == official(row["url"]) and
                (expected["citation_level"] == "turn") == bool(row["external_id"]), case["id"])
        for link in expected["reviewed_links"]:
            assertion = ledger[link["assertion"]]
            reply = records[assertion["target_route"]]
            require(link["route_id"] == assertion["target_route"] and link["official_url"] == official(reply["url"]) and
                    link["source_value_sha256"] == reply["value_sha256"], "reviewed reply endpoint changed")
            require(assertion["source_route"] == expected["route_id"] and
                    assertion["target_route"] in records and
                    assertion["predicate"]["@id"].endswith(":answeredBy"), "reviewed reply changed")
        verified.append(case["id"])

    # Measure recall against complete source values, including words beyond a phone excerpt.
    days = Counter()
    hits = []
    for key, row in records.items():
        if start <= row["day"] <= end:
            days[row["day"]] += 1
            match = re.search(r"\bsynergy\b", row["text"], re.IGNORECASE)
            if match:
                hits.append({"date": row["day"], "speaker": plain(row["attributed_to"]),
                             "route_id": key, "url": official(row["url"]),
                             "first_match_offset": match.start(), "within_phone_excerpt": match.end() <= EXCERPT,
                             "source_value_sha256": row["value_sha256"], "source_api": row["capture"]["url"]})
    return {"schema": "hansard-retrieval-source-audit.v1", "snapshot": cases["snapshot"],
            "bundle_id": cases["bundle_id"], "verified_cases": verified,
            "literal": "Synergy", "interval": [start, end], "source_turns_by_day": dict(sorted(days.items())),
            "excerpt_characters": EXCERPT, "literal_matches": sorted(hits, key=lambda h: (h["date"], h["route_id"]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True, help="private capture root containing manifest.json")
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit(args.capture, json.loads(args.cases.read_bytes()), json.loads(REVIEWED.read_bytes()))
    data = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(data, encoding="utf-8")
    else:
        print(data, end="")


if __name__ == "__main__":
    main()
