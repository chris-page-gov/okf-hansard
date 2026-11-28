"""Build blinded, static controls for a day-list retrieval-path trial."""

import argparse
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
import re
from urllib.parse import urljoin, urlsplit, urlunsplit
from uuid import uuid4


class DayList(HTMLParser):
    """Read section links and their visible labels from the producer day list."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self._item = None
        self._anchor = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "li":
            if self._item is not None:
                raise ValueError("Nested list items are not supported in the day list.")
            self._item = {"title": "", "house": "", "turn_count": None, "href": None}
        elif tag == "a" and self._item is not None:
            if self._item["href"] is not None:
                raise ValueError("Each day-list section must have exactly one link.")
            self._item["href"] = attrs.get("href")
            self._anchor = True

    def handle_data(self, data):
        if self._item is None:
            return
        if self._anchor:
            self._item["title"] += data
        else:
            self._item["_tail"] = self._item.get("_tail", "") + data

    def handle_endtag(self, tag):
        if tag == "a":
            self._anchor = False
        elif tag == "li" and self._item is not None:
            tail = self._item.pop("_tail", "")
            match = re.fullmatch(r"\s*·\s*(.+?)\s*·\s*(\d+)\s+turns\s*", tail)
            if not match or not self._item["href"] or not self._item["title"].strip():
                raise ValueError("Day-list item does not match contribution_context markup.")
            self._item["title"] = " ".join(self._item["title"].split())
            self._item["house"], count = match.groups()
            self._item["turn_count"] = int(count)
            self.items.append(self._item)
            self._item = None


def _http_url(value, label, directory=False, allow_fragment=False):
    try:
        parsed = urlsplit(value)
        parsed.port  # Reject invalid explicit ports.
    except (ValueError, TypeError):
        raise ValueError(f"{label} must be an absolute HTTP[S] URL.") from None
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username
            or parsed.password or parsed.query or (parsed.fragment and not allow_fragment)):
        raise ValueError(f"{label} must be an absolute HTTP[S] URL without credentials, query or fragment.")
    if directory and not parsed.path.endswith("/"):
        raise ValueError("--public-url must name a directory and end with '/'.")
    return parsed


def _origin(url):
    p = urlsplit(url)
    port = p.port or (443 if p.scheme == "https" else 80)
    return p.scheme.lower(), (p.hostname or "").lower(), port


def _relative_href(public_url, destination):
    source = urlsplit(public_url)
    target = urlsplit(destination)
    if _origin(public_url) != _origin(destination):
        raise ValueError("Relative navigation cannot be equivalent across origins.")
    href = posixpath.relpath(target.path, source.path)
    if target.query:
        href += "?" + target.query
    if target.fragment:
        href += "#" + target.fragment
    resolved = urljoin(public_url, href)
    if resolved != destination:
        raise ValueError("Could not construct an equivalent relative destination.")
    return href


def _canonical_items(day_file, base_url):
    parser = DayList()
    try:
        parser.feed(day_file.read_text(encoding="utf-8"))
        parser.close()
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"Cannot read day list: {exc}") from exc
    if not parser.items:
        raise ValueError("Day list contains no section links.")
    for item in parser.items:
        resolved = urljoin(base_url, item["href"])
        p = _http_url(resolved, "Resolved section destination", allow_fragment=True)
        if _origin(resolved) != _origin(base_url):
            raise ValueError("Every section destination must share the canonical day-list origin.")
        item["destination"] = urlunsplit(p)
        del item["href"]
    return parser.items


def _write_condition(root, condition_id, items, public_url, representation, navigation):
    filename = f"{uuid4()}.{'html' if representation == 'html' else 'json'}"
    rows = []
    for item in items:
        destination = item["destination"]
        href = destination if navigation == "absolute" else _relative_href(public_url, destination)
        rows.append({"title": item["title"], "house": item["house"],
                     "turn_count": item["turn_count"], "destination": href})
    path = root / filename
    if representation == "json":
        path.write_text(json.dumps({"sections": rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        lis = "\n".join(
            f'<li><a href="{escape(row["destination"], quote=True)}">{escape(row["title"])}</a>'
            f' · {escape(row["house"])} · {row["turn_count"]} turns</li>' for row in rows)
        document = ('<!doctype html><html lang="en-GB"><meta charset="utf-8">'
                    '<meta name="viewport" content="width=device-width, initial-scale=1">'
                    f'<title>Sections · Hansard</title><main><ul>{lis}</ul></main></html>\n')
        path.write_text(document, encoding="utf-8")
    return {"id": condition_id, "file": filename, "sha256": sha256(path.read_bytes()).hexdigest(),
            "sections": rows}


def build(day_file, base_url, output, public_url, operator_manifest=None):
    operator = operator_manifest or output.parent / (output.name + ".operator.json")
    if operator.resolve().is_relative_to(output.resolve()):
        raise ValueError("The operator manifest must be outside the public controls directory.")
    _http_url(base_url, "--base-url")
    _http_url(public_url, "--public-url", directory=True)
    if _origin(base_url) != _origin(public_url):
        raise ValueError("--public-url and --base-url must share an origin.")
    items = _canonical_items(day_file, base_url)
    output.mkdir(parents=True, exist_ok=True)
    conditions = []
    for representation in ("html", "json"):
        for navigation in ("absolute", "relative"):
            label = f"{representation}_{navigation}"
            conditions.append(_write_condition(output, label, items, public_url, representation, navigation))
    # Compare semantic destinations, not their absolute/relative spelling.
    semantic = [{"title": i["title"], "house": i["house"], "turn_count": i["turn_count"],
                 "destination": i["destination"]} for i in items]
    digest = sha256(json.dumps(semantic, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    for condition in conditions:
        observed = []
        for row in condition["sections"]:
            url = row["destination"] if condition["id"].endswith("absolute") else urljoin(public_url, row["destination"])
            observed.append({**row, "destination": url})
        if observed != semantic:
            raise ValueError(f"Condition {condition['id']} is not semantically equivalent.")
    manifest = {"schema": "retrieval-control-equivalence.v1", "semantic_sha256": digest,
                "section_count": len(items), "conditions": [
                    {"id": c["id"], "file": c["file"], "sha256": c["sha256"]} for c in conditions]}
    operator.parent.mkdir(parents=True, exist_ok=True)
    operator.write_text(json.dumps({"equivalence": manifest, "condition_mapping": {
        c["id"]: {"file": c["file"], "sections": c["sections"]} for c in conditions}},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest, operator


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day-file", required=True, type=Path, help="canonical context/YYYY-MM-DD/index.html")
    parser.add_argument("--base-url", required=True, help="public canonical day-list HTTP[S] URL")
    parser.add_argument("--output", required=True, type=Path, help="directory for static control pages")
    parser.add_argument("--public-url", required=True, help="deployed controls directory URL, ending in '/'")
    parser.add_argument("--operator-manifest", type=Path, help="operator-only map written outside --output")
    args = parser.parse_args()
    try:
        manifest, operator = build(args.day_file, args.base_url, args.output, args.public_url, args.operator_manifest)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps({"equivalence": manifest, "operator_manifest": str(operator.resolve())}, indent=2))


if __name__ == "__main__":
    main()
