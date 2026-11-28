"""Compare a published voice evidence card with source-audited literal mentions in a date range."""

import argparse
from http.client import HTTPException
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit

from probe_retrieval import CASES, Trace, digest, one, require


def score(card, source):
    start, end = source["interval"]
    expected = {row["url"] for row in source["literal_matches"]}
    actual = set()
    for url in re.findall(r'https://hansard\.parliament\.uk/[^\s<>"]+', card):
        parts = urlsplit(url)
        day = re.fullmatch(r"/(?:Commons|Lords)/(\d{4}-\d{2}-\d{2})/debates/.*", parts.path)
        if day and start <= day[1] <= end and parts.fragment.startswith("contribution-"):
            actual.add(url)
    return {"expected": len(expected), "found": sorted(expected & actual), "missing": sorted(expected - actual),
            "other_in_range": sorted(actual - expected), "all_literal_mentions_linked": expected <= actual}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", required=True)
    parser.add_argument("--concept", default="synergy-dwp")
    parser.add_argument("--audit", type=Path, default=CASES.parent / "results/source-audit.json")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    source = json.loads(args.audit.read_bytes())
    # The directory can live at the origin root on a mirror or below a project path.
    trace = Trace(args.collection, args.collection, requests=3, byte_budget=80*1024)
    result = {"snapshot": source["snapshot"], "concept": args.concept, "interval": source["interval"],
              "hops": trace.events}
    try:
        result.update(read_card(trace, args.collection, args.concept, source))
        code = 0 if result["all_literal_mentions_linked"] else 1
    except (ValueError, KeyError, TypeError, IndexError, OSError, HTTPException) as exc:
        result.update(stopped_at=trace.stage, reason=str(exc))
        code = 2
    data = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(data, encoding="utf-8")
    else:
        print(data, end="")
    return code


def read_card(trace, collection, concept, source):
    url, raw = trace.get("collection", collection, "application/json")
    bundle = one([b for b in json.loads(raw)["bundles"] if b["id"] == source["bundle_id"]], "selected bundle")
    require(bundle["snapshot"] == source["snapshot"], "wrong published snapshot")
    card = bundle["voice_evidence"][concept]
    _, raw = trace.get("voice evidence", urljoin(url, card["url"]), "text/plain")
    require(len(raw) == card["bytes"] and digest(raw) == card["sha256"] and card["snapshot"] == source["snapshot"],
            "voice evidence differs from its descriptor")
    return score(raw.decode("utf-8"), source)


if __name__ == "__main__":
    raise SystemExit(main())
