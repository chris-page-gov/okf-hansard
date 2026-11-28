"""Assemble a small, source-linked worked example from one verified capture."""

from datetime import date
import json
from pathlib import Path
import re
from urllib.parse import urlencode

from capture import sha
from hansard_access import NOVEMBER, mention_postings, read
from model import read_sittings


EVIDENCE = "synergy-evidence.txt"
CONCEPT_MATCHES = "synergy-matches.json"
CONCEPT = "synergy-dwp"
CONTEXT = Path(__file__).resolve().parents[1] / "docs/pages/synergy-context.txt"
LICENCE = "https://www.parliament.uk/site-information/copyright/open-parliament-licence/"


def human_date(value):
    parsed = date.fromisoformat(value)
    return f"{parsed.day} {parsed:%B %Y}"


def match_windows(text, phrases, limit=620):
    """Return a count and up to two distinct bounded, word-aligned match windows."""
    text = " ".join(text.split())
    hits = []
    for phrase in phrases:
        pattern = re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", re.IGNORECASE)
        hits.extend((match.start(), match.end()) for match in pattern.finditer(text))
    hits = sorted(set(hits))
    windows = []
    for start_hit, end_hit in hits:
        left = max(0, start_hit - limit // 2)
        right = min(len(text), left + limit)
        if left:
            boundary = text.find(" ", left, start_hit)
            left = boundary + 1 if boundary >= 0 else start_hit
        if right < len(text):
            boundary = text.rfind(" ", end_hit, right)
            right = boundary if boundary >= end_hit else end_hit
        excerpt = ("… " if left else "") + text[left:right] + (" …" if right < len(text) else "")
        if not any(lo <= start_hit and end_hit <= hi for lo, hi, _ in windows):
            windows.append((left, right, excerpt))
    if len(windows) > 2:
        windows = [windows[0], windows[-1]]
    return len(hits), [row[2] for row in windows]


def literal_candidates(parts, records, start, through, term="Synergy", limit=620):
    """Return turns containing the literal whole word, independent of the alias profile."""
    pattern = re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)", re.IGNORECASE)
    candidates = []
    for route, record in records.items():
        if not start <= record["day"] <= through:
            continue
        text = " ".join(record["text"].split())
        matches = list(pattern.finditer(text))
        if not matches:
            continue
        count, excerpts = match_windows(text, [term], limit)
        candidates.append({"route": route, "record": record, "excerpts": excerpts,
                           "occurrences": count})
    return sorted(candidates, key=lambda row: (row["record"]["day"], row["record"].get("order", 0)))


def coverage_details(coverage, history, days):
    backfill = coverage["backfill"]
    first, last = human_date(backfill["from"]), human_date(backfill["through"])
    lines = [
        f"Capture contains {coverage['contributions']:,} text contributions on {len(days)} sitting dates "
        f"from {human_date(days[0])} to {human_date(days[-1])}.",
        "Sitting dates (ISO) " + ", ".join(days) + ".",
        "A House marked ‘no calendar sitting’ had no sitting listed in the official parliamentary "
        "calendar for that date. Missing required sources for a scheduled House stop publication.",
        f"Configured historical checks ran from {first} to {last} inclusive. "
        f"{backfill['complete']:,} of {backfill['entities']:,} entity checks completed.",
    ]
    archive = backfill.get("archive")
    if archive:
        start = human_date(max(row[0] for row in archive.values()))
        end = human_date(min(row[1] for row in archive.values()))
        indexed = backfill["archive_entities"]
        lines.append(f"The main local archive supplies matches from {start} to {end} for "
                     f"{indexed:,} entities in its matching profile. The official Hansard search fills "
                     "the windows outside that span for those entities and checks the full historical "
                     "window for entities outside the archive profile.")
    if older := history.get("older_archive"):
        ranges = older["ranges"].values()
        lines.append(f"A separate older index uses its own matching profile. Its processed House sittings "
                     f"span {human_date(min(row[0] for row in ranges))} to {human_date(max(row[1] for row in ranges))}. "
                     f"It records {older['source_gaps']} unresolved source gaps in that processed range.")
    lines.append("Source verification and capture scope are recorded in the coverage file linked below.")
    lines.append("Historical matches use configured names and aliases. A matched name alone does not establish the programme identity.")
    return lines


def write_evidence(site, release, capture, coverage, history, snapshot):
    manifest = (capture / "manifest.json").read_bytes()
    if sha(manifest) != read(release / "receipt.json")["manifest_sha256"]:
        raise ValueError("The worked evidence requires the verified sitting capture.")
    postings = mention_postings(site, CONCEPT, history["entities"][CONCEPT],
                                include_literal=False, snapshot=snapshot)
    captured = [row for row in postings if row["layer"] == "captured"]
    previous = [row for row in postings if row["layer"] != "captured"]
    days = history["days"]
    parts, records, _, _ = read_sittings(capture, json.loads(manifest), min(days), max(days))
    capture_range = (min(days), max(days))
    literal = literal_candidates(parts, records, *capture_range)
    profile = read(release / "analysis-profile.json")["entities"][CONCEPT]
    aliases = [history["entities"][CONCEPT].get("label", "Synergy"), *profile.get("aliases", [])]
    match_rows = {}
    for source in captured:
        record = records.get(source["id"])
        if record is None:
            raise ValueError("A configured Synergy posting has no captured source passage.")
        if record["url"] != source["hansard"]:
            raise ValueError("A configured Synergy posting's source link differs from its captured passage.")
        alias_count, alias_excerpts = match_windows(record["text"], aliases)
        match_rows[source["id"]] = {
            "id": source["id"], "date": source["date"], "house": record["house"],
            "speaker": record.get("attributed_to") or source.get("speaker"),
            "hansard": source["hansard"], "section": record["part"], "order": record["order"],
            "excerpts": alias_excerpts or match_windows(record["text"], ["Synergy"])[1],
            "basis": "configured alias",
            "occurrences": alias_count, "source_value_sha256": record["value_sha256"],
        }
    for candidate in literal:
        route, record = candidate["route"], candidate["record"]
        if route in match_rows:
            continue
        match_rows[route] = {
            "id": route, "date": record["day"], "house": record["house"],
            "speaker": record.get("attributed_to"), "hansard": record["url"],
            "section": record["part"], "order": record["order"],
            "excerpts": candidate["excerpts"], "basis": "literal name",
            "occurrences": candidate["occurrences"],
            "source_value_sha256": record["value_sha256"],
        }
    matches = sorted(match_rows.values(), key=lambda row: (row["date"], row["order"]))
    (site / CONCEPT_MATCHES).write_text(json.dumps(
        {"schema": "hansard-concept-matches.v1", "snapshot": snapshot, "concept": CONCEPT,
         "literal_search": {"term": "Synergy", "case_sensitive": False,
                            "whole_word": True, "from": capture_range[0], "through": capture_range[1]},
         "matches": matches}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    timeline = NOVEMBER + "history.html?" + urlencode({"entity": CONCEPT})
    sections = [
        "Synergy programme in Hansard",
        f"Snapshot {snapshot}",
        f"Latest sitting {days[-1]}",
        f"{len(matches)} distinct captured turns plus {len(previous)} historical alias matches.",
        "",
        *coverage_details(coverage, history, days),
        "",
        CONTEXT.read_text(encoding="utf-8").strip(),
        "",
        "Captured contributions and Hansard excerpts",
    ]
    sections.extend(("", "Each captured turn appears once.",
                     f"Supplementary literal candidates use a whole-word, case-insensitive search for “Synergy” across captured turn text from {human_date(capture_range[0])} to {human_date(capture_range[1])} inclusive. Literal-only results do not establish that the passage concerns the DWP programme. This route supplements and does not change the configured historical name and alias matching profile."))
    for item in matches:
        record = records[item["id"]]
        if record["url"] != item["hansard"]:
            raise ValueError("A worked example's source link differs from the captured passage.")
        venue = "Commons, Westminster Hall" if record["section"] == "WestHall" else item["house"]
        sections.extend(("", f"{human_date(item['date'])} · {venue} · {item['speaker'] or 'Speaker unlabelled'}",
                         parts[record["part"]]["title"], item["hansard"],
                         f"Match basis · {item['basis']}. Occurrences · {item['occurrences']}.",
                         *(f"“{excerpt}”" for excerpt in item["excerpts"])))
    sections.extend(("", "Earlier alias matches",
                     "These links are candidates identified by the historical matcher.",
                     f"The main local archive supplies {sum(row['layer'] == 'archive' for row in previous)}. "
                     f"The older index supplies {sum(row['layer'] == 'older archive' for row in previous)}."))
    sections.extend(f"- {human_date(row['date'])} · {row['house']} · {row['speaker'] or 'Speaker unlabelled'} · {row['hansard']}"
                    for row in previous)
    sections.extend(("", f"Contribution timeline {timeline}", f"Coverage {NOVEMBER}coverage.json",
                     f"Contains Parliamentary information licensed under the Open Parliament Licence v3.0 {LICENCE}", ""))
    content = "\n".join(sections)
    (site / EVIDENCE).write_text(content, encoding="utf-8")
    return content
