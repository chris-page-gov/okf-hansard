#!/usr/bin/env python3
"""Correlate a private Sites/server log with one trial UUID.

Only anonymous route stage, method, status and timestamp are written. A match
shows that a client requested a route; it cannot identify which client did so.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID


UUID_RE = re.compile(r"(?i)(?<![0-9a-f])([0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})(?![0-9a-f])")
COMBINED_RE = re.compile(r'\[[^]]+\].*?"([A-Z]+)\s+(\S+)\s+HTTP/[^\"]+"\s+(\d{3})')
SAFE_METHODS = {"GET", "HEAD", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"}


def valid_trial(value: str) -> str:
    try:
        parsed = UUID(value)
    except (ValueError, AttributeError) as exc:
        raise argparse.ArgumentTypeError("--trial must be a UUIDv4") from exc
    if parsed.version != 4 or str(parsed) != value.lower():
        raise argparse.ArgumentTypeError("--trial must be a UUIDv4")
    return str(parsed)


def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        return None
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def has_trial(value, trial):
    if not isinstance(value, str):
        return False
    # Match a UUID as a whole token in the request path/query, including
    # common trial-<uuid> routes; do not match UUID prefixes or extensions.
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    return any(match.group(1).lower() == trial
               for component in (parts.path, parts.query) for match in UUID_RE.finditer(component))


def stage_for(path):
    route = urlsplit(path).path.lower()
    if re.fullmatch(r"/trial-[^/]+\.json", route):
        return "collection"
    if re.search(r"/november/trial-[^/]+\.txt$", route):
        return "topic_evidence"
    if re.search(r"/november/matches/trial-[^/]+\.json$", route):
        return "match_excerpts"
    if re.search(r"/context/[^/]+\.json$", route):
        return "context_index"
    if re.search(r"/context/\d{4}-\d{2}-\d{2}/(?:index|trial-[^/]+)\.html$", route):
        return "day_list"
    if route.endswith(".json"):
        return "json"
    if route.endswith(".html") or route.endswith(".htm"):
        return "html"
    return "other"


def event(method, path, status, when):
    if not isinstance(path, str) or not path.startswith(("/", "https://", "http://")):
        return None
    try:
        status = int(status)
    except (TypeError, ValueError):
        return None
    when = timestamp(when)
    if when is None or not 100 <= status <= 599:
        return None
    method = method.upper() if isinstance(method, str) else ""
    if method not in SAFE_METHODS:
        method = "OTHER"
    try:
        stage = stage_for(path)
    except ValueError:
        return None
    return {"stage": stage, "method": method, "status": status, "time": when}


def read_records(path):
    """Read either observed Sites result JSON or JSON Lines server records."""
    raw = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = None
    if isinstance(data, dict):
        for key, time_key in (("log_events", "utc"), ("site_log", "time")):
            rows = data.get(key)
            if isinstance(rows, list):
                return [(row.get("method"), row.get("path"), row.get("status"), row.get(time_key))
                        for row in rows if isinstance(row, dict)]
        if any(key in data for key in ("path", "request")):
            return [(data.get("method"), data.get("path", data.get("request")), data.get("status"),
                     data.get("time", data.get("utc", data.get("timestamp"))))]
        return []
    records = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            match = COMBINED_RE.search(line)
            if not match:
                continue
            method, request, status = match.groups()
            # Combined log timestamp is the first bracketed field.
            when_match = re.search(r"\[([^]]+)\]", line)
            when = when_match.group(1) if when_match else None
            try:
                when = datetime.strptime(when, "%d/%b/%Y:%H:%M:%S %z").isoformat() if when else None
            except ValueError:
                when = None
            records.append((method, request, status, when))
            continue
        if isinstance(row, dict):
            records.append((row.get("method"), row.get("path", row.get("request")),
                            row.get("status"), row.get("time", row.get("utc", row.get("timestamp")))))
    return records


def correlate(records, trial):
    matches = []
    parseable = False
    for method, path, status, when in records:
        item = event(method, path, status, when)
        if item is not None:
            parseable = True
            if has_trial(path, trial):
                matches.append(item)  # Repeated delivery is a separate request.
    observation = "observed" if matches else ("zero_observed" if parseable else "no_parseable_logs")
    return {"matched_requests": len(matches),
            "observation": observation,
            "events": matches}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="private Sites result JSON, JSON Lines, or combined server log")
    parser.add_argument("--trial", required=True, type=valid_trial, help="trial UUIDv4 to correlate")
    args = parser.parse_args(argv)
    try:
        records = read_records(args.input)
    except (OSError, UnicodeError) as exc:
        parser.error(f"cannot read input ({exc.__class__.__name__})")
    result = correlate(records, args.trial)
    print(json.dumps(result, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
