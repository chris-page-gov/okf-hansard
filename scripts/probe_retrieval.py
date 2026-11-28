"""Trace the published paths to a pinned Hansard turn without a model or host API."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
from http.client import HTTPException
import json
from pathlib import Path
import posixpath
import re
import sys
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import unquote, urldefrag, urljoin, urlsplit, urlunsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
from uuid import uuid4
from xml.etree.ElementTree import Element, SubElement

CASES = Path(__file__).resolve().parents[1] / "evaluation/retrieval-paths/cases.json"
ROUTES = ("collection", "interval", "context", "day", "turn")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
        "source", "track", "wbr"}


class ProbeError(ValueError):
    """A missing or conflicting piece of retrieval evidence."""


def require(condition, reason):
    if not condition:
        raise ProbeError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def words(node):
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


class Page(HTMLParser):
    """Read the static HTML, retaining boundaries between individual articles."""
    def __init__(self, raw):
        super().__init__()
        self.root = Element("document")
        self.stack = [self.root]
        self.feed(raw.decode("utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        node = SubElement(self.stack[-1], tag, dict(attrs))
        if tag not in VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        node = self.stack[-1]
        if len(node):
            node[-1].tail = (node[-1].tail or "") + data
        else:
            node.text = (node.text or "") + data


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def public_url(url):
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


class Trace:
    def __init__(self, collection, context, requests, byte_budget):
        self.collection = collection
        self.context = context
        self.scope = urljoin(context, ".")
        self.requests = requests
        self.byte_budget = byte_budget
        self.events = []
        self.bytes = 0
        self.stage = "start"
        self.opener = build_opener(NoRedirect())
        for url in (collection, context):
            u = urlsplit(url)
            require(u.scheme in ("https", "http") and u.hostname and u.username is None and
                    u.password is None and not u.fragment, "invalid public starting URL")
        require(urlsplit(collection)[:2] == urlsplit(context)[:2], "entry URLs have different origins")

    def check_url(self, url):
        u = urlsplit(url)
        decoded = unquote(u.path)
        require(u[:2] == urlsplit(self.context)[:2] and u.username is None and u.password is None,
                "link leaves selected origin")
        require(not re.search(r"[\\\x00-\x1f]", decoded) and "%" not in decoded and
                ".." not in decoded.split("/"), "unsafe link path")
        require(url == self.collection or posixpath.normpath(decoded).startswith(
                unquote(urlsplit(self.scope).path)), "link leaves selected context directory")

    def get(self, stage, url, kind):
        self.stage = stage
        url = urldefrag(url).url
        while True:
            self.check_url(url)
            require(len(self.events) < self.requests, "request budget exhausted")
            limit = min(80 * 1024, self.byte_budget - self.bytes)
            require(limit > 0, "byte budget exhausted")
            tick = monotonic()
            row = {"stage": stage, "url": public_url(url), "method": "GET"}
            self.events.append(row)
            try:
                request = Request(url, headers={"User-Agent": "Hansard-OKF-Retrieval-Probe/1.0",
                                                "Accept-Encoding": "identity"})
                try:
                    response = self.opener.open(request, timeout=12)
                except HTTPError as exc:
                    response = exc
                with response:
                    status = response.status
                    row["status"] = status
                    if status in (301, 302, 303, 307, 308):
                        location = response.headers.get("Location")
                        require(location, "redirect without a location")
                        url = urldefrag(urljoin(url, location)).url
                        continue
                    require(status == 200, f"HTTP {status}")
                    media = response.headers.get_content_type()
                    row["content_type"] = media
                    require(media == kind, f"expected {kind}, received {media}")
                    raw = response.read(limit + 1)
                    self.bytes += len(raw)
                    row.update(bytes=len(raw), sha256=digest(raw))
                    require(len(raw) <= limit, "resource exceeds the byte limit")
                    return url, raw
            finally:
                row["elapsed_ms"] = round(1000 * (monotonic() - tick))


def evidence(article):
    heading = words(article.find("h2"))
    passage = words(article.find("p"))
    printed = words(article.find("p/code"))
    links = [a.get("href") for a in article.findall("a")
             if "in Hansard" in words(a)]
    require(links == [printed] and printed.startswith("https://hansard.parliament.uk/"),
            "printed citation and attached official source disagree")
    provenance = article.find("details/p")
    require(provenance is not None and provenance.text, "missing turn provenance")
    sha = re.search(r"Source value SHA-256 ([0-9a-f]{64})", words(provenance))
    require(sha is not None, "missing source-value digest")
    return {"heading": heading, "excerpt_sha256": digest(passage.encode()),
            "route_id": provenance.text.strip(), "source_value_sha256": sha[1],
            "official_url": printed,
            "citation_level": "turn" if urlsplit(printed).fragment.startswith("contribution-") else "section",
            "reviewed_links": [{"assertion": a.get("data-assertion"), "target": a.get("href"),
                                "label": words(a)} for a in article.findall("a") if a.get("data-assertion")]}


def one(items, description):
    require(len(items) == 1, f"expected one {description}, found {len(items)}")
    return items[0]


def navigate(trace, case, route, fixture):
    query = case["query"]
    date = query["date"]
    context = trace.context
    if route in ("collection", "interval"):
        base, raw = trace.get("collection", trace.collection, "application/json")
        bundle = one([b for b in json.loads(raw)["bundles"] if b["id"] == fixture["bundle_id"]], "selected bundle")
        require(bundle["snapshot"] == fixture["snapshot"], "collection snapshot mismatch")
        require(bundle["declared_okf_version"] == fixture["okf_version"], "unexpected core version")
        entry = bundle["entrypoints"]["contribution_context"]
        context = urljoin(base, entry["url"])
    if route in ("collection", "context"):
        base, raw = trace.get("context", context, "application/json")
        if route == "collection":
            require(len(raw) == entry["bytes"] and digest(raw) == entry["sha256"],
                    "advertised context digest or length mismatch")
        require(digest(raw) == fixture["context_sha256"], "context differs from the pinned index")
        index = json.loads(raw)
        require(index["snapshot"] == fixture["snapshot"], "context snapshot mismatch")
        require(date in index["days"], "date absent from this context index")
        day_url = urljoin(base, index["days"][date]["url"])
    elif route == "interval":
        span = case["interval"]
        template = bundle["date_templates"]["range"]
        require(template.count("{start}") == template.count("{end}") == 1, "unexpected range template")
        address = template.replace("{start}", span["start"]).replace("{end}", span["end"])
        base, raw = trace.get("range", urljoin(base, address), "application/json")
        require(digest(raw) == span["sha256"], "range catalogue differs from the pinned catalogue")
        catalogue = json.loads(raw)
        require(catalogue["interval"] == span["start"] + "/" + span["end"] and
                catalogue["snapshot"] == fixture["snapshot"], "wrong range or snapshot")
        day = one([row for row in catalogue["dates"] if row["date"] == date], "sitting in range")
        day_url = urljoin(base, day["sections"])
    elif route == "day":
        day_url = urljoin(context, case["given_day"])
    if route != "turn":
        base, raw = trace.get("day", day_url, "text/html")
        day = Page(raw).root
        require(words(day.find(".//h1")) == f"Contributions on {date}", "wrong sitting day")
        choice = one([a for a in day.findall(".//li/a") if words(a) == query["debate"]], "debate link")
        page_url = urljoin(base, choice.attrib["href"])
    else:
        page_url = urljoin(context, case["given_page"])
    seen = set()
    while True:
        require(urldefrag(page_url).url not in seen, "pagination cycle")
        url, raw = trace.get("turn", page_url, "text/html")
        require(url not in seen, "pagination cycle")
        seen.add(url)
        page = Page(raw).root
        require(words(page.find(".//h1")) == query["debate"], "wrong debate")
        require(fixture["snapshot"] in words(page.find(".//footer")), "evidence snapshot mismatch")
        matches = [a for a in page.findall(".//article") if query["speaker"].casefold() in
                   words(a.find("h2")).casefold() and query["cue"].casefold() in words(a.find("p")).casefold()]
        if matches:
            article = one(matches, "matching turn on page")
            result = evidence(article)
            for link in result["reviewed_links"]:
                destination, fragment = urldefrag(urljoin(url, link["target"]))
                target_page = page
                if destination != url:
                    _, target_raw = trace.get("reviewed reply", destination, "text/html")
                    target_page = Page(target_raw).root
                    require(fixture["snapshot"] in words(target_page.find(".//footer")), "reply snapshot mismatch")
                target = one([a for a in target_page.findall(".//article") if a.get("id") == fragment],
                             "reviewed relationship target")
                target_evidence = evidence(target)
                for field in ("route_id", "heading", "official_url", "source_value_sha256"):
                    link[field] = target_evidence[field]
            wrong = [key for key, expected in case["expected"].items() if result.get(key) != expected]
            require(not wrong, "turn differs from pinned evidence: " + ", ".join(wrong))
            return {"evidence_page": public_url(url) + "#" + article.attrib["id"], **result}
        more = page.findall('.//nav/a[@rel="next"]')
        page_url = urljoin(url, one(more, "next page for unmatched turn").attrib["href"])


def run(collection, context, fixture, case, route, requests=15, byte_budget=512*1024):
    trace = Trace(collection, context, requests, byte_budget)
    result = {"trial": str(uuid4()), "case": case["id"], "entry": route, "snapshot": fixture["snapshot"],
              "started_utc": datetime.now(timezone.utc).isoformat(), "hops": trace.events}
    try:
        result["evidence"] = navigate(trace, case, route, fixture)
        result["status"] = "pass"
    except (ValueError, KeyError, TypeError, IndexError, OSError, HTTPException) as exc:
        result.update(status="fail", stopped_at=trace.stage, reason=str(exc))
    result["bytes_read"] = trace.bytes
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", required=True, help="public collection directory URL")
    parser.add_argument("--context", required=True, help="public context index URL on the same host")
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--case", action="append", help="case identifier; default all")
    parser.add_argument("--route", action="append", choices=ROUTES, help="default all")
    parser.add_argument("--requests", type=int, default=15)
    parser.add_argument("--bytes", type=int, default=512*1024)
    parser.add_argument("--output", type=Path, help="write the JSON receipt to this path")
    args = parser.parse_args()
    if args.requests < 1 or args.bytes < 1:
        parser.error("request and byte budgets must be positive")
    fixture = json.loads(args.cases.read_bytes())
    cases = [c for c in fixture["cases"] if not args.case or c["id"] in args.case]
    if not cases or (args.case and set(args.case) - {c["id"] for c in cases}):
        parser.error("unknown or missing test case")
    rows = [run(args.collection, args.context, fixture, case, route, args.requests, args.bytes)
            for case in cases for route in (args.route or ROUTES)]
    report = {"schema":"hansard-retrieval-probe.v1", "client":"Hansard-OKF-Retrieval-Probe/1.0",
              "budget":{"requests_per_trial":args.requests,"bytes_per_trial":args.bytes},
              "cases_sha256":digest(args.cases.read_bytes()), "results":rows}
    output = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)
    return int(any(row["status"] != "pass" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
