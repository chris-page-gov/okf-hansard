"""Run the real consumer against a small static site mounted below an arbitrary prefix."""

from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from threading import Thread
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from probe_retrieval import ROUTES, run
from probe_topic_recall import score


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.requests_seen.append(self.path)
        code, media, body = self.server.routes.get(self.path, (404, "text/plain", b""))
        self.send_response(code)
        self.send_header("Location" if code == 302 else "Content-Type", media)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class PortableProbeTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.server.requests_seen = []
        self.routes = self.server.routes = {}
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        self.directory = "/arbitrary/mount/"
        self.index = self.directory + "records/index.json"
        self.collection = self.directory + "collection.json"
        self.day = self.directory + "records/date/index.html"
        self.turn = self.directory + "records/date/part.html"
        self.anchor = "https://hansard.parliament.uk/Commons/example#contribution-123"
        self.text = "clarity on rural roads"
        self.hash = sha256(b"source").hexdigest()
        self.case = {"id": "retrieval", "query": {"date": "date", "debate": "Debate",
                     "speaker": "One", "cue": "rural roads"}, "given_day": "date/index.html",
                     "given_page": "date/part.html", "expected": {"heading": "Turn 1 · One",
                     "excerpt_sha256": sha256(self.text.encode()).hexdigest(), "route_id": "contribution/1",
                     "source_value_sha256": self.hash, "official_url": self.anchor,
                     "citation_level": "turn", "reviewed_links": []}}
        index_body = json.dumps({"snapshot": "s", "days": {"date": {"url": "date/index.html"}}}).encode()
        digest = sha256(index_body).hexdigest()
        self.fixture = {"bundle_id": "b", "snapshot": "s", "okf_version": "0.3", "context_sha256": digest}
        entry = {"url": "records/index.json", "bytes": len(index_body), "sha256": digest}
        span = {"snapshot": "s", "interval": "a/b", "dates": [{"date": "date", "sections": "../../date/index.html"}]}
        span_raw = json.dumps(span).encode()
        self.routes[self.directory + "records/ranges/a/b.json"] = 200, "application/json", span_raw
        self.case["interval"] = {"start": "a", "end": "b", "sha256": sha256(span_raw).hexdigest()}
        bundle = {"date_templates": {"range": "records/ranges/{start}/{end}.json"}, "id": "b", "snapshot": "s", "declared_okf_version": "0.3",
                  "entrypoints": {"contribution_context": entry}}
        self.routes[self.collection] = 200, "application/json", json.dumps({"bundles": [bundle]}).encode()
        self.routes[self.index] = 200, "application/json", index_body
        self.routes[self.day] = 200, "text/html", b'<h1>Contributions on date</h1><li><a href="part.html">Debate</a></li>'
        self.article = (f'<article id="turn-1"><h2>Turn 1 · One</h2><p>{self.text}</p>'
                        f'<a href="{self.anchor}">Turn in Hansard</a><p><code>{self.anchor}</code></p>'
                        f'<details><p>contribution/1<br>Source value SHA-256 {self.hash}</p></details></article>')
        self.set_page(self.article)

    def set_page(self, html, snapshot="s"):
        self.routes[self.turn] = 200, "text/html", f'<h1>Debate</h1>{html}<footer>{snapshot}</footer>'.encode()

    def probe(self, route="collection", **kwargs):
        return run(self.origin + self.collection, self.origin + self.index, self.fixture, self.case, route, **kwargs)

    def test_all_five_routes_at_a_nested_mount(self):
        for route, hops in zip(ROUTES, (4, 4, 3, 2, 1), strict=True):
            with self.subTest(route=route):
                row = self.probe(route)
                self.assertEqual("pass", row["status"], row)
                self.assertEqual(hops, len(row["hops"]))

    def test_pagination_does_not_allow_citations_from_neighbouring_articles(self):
        self.routes[self.turn.replace("part.html", "more.html")] = self.routes[self.turn]
        neighbour = self.article.replace("rural roads", "different wording")
        self.set_page(neighbour + '<nav><a rel="next" href="more.html">Next</a></nav>')
        self.assertEqual("pass", self.probe()["status"])
        self.set_page(self.article.replace(self.anchor, self.anchor+"-wrong", 1) + neighbour)
        self.assertIn("disagree", self.probe()["reason"])
        self.set_page(self.article.replace(self.anchor, self.anchor+"-wrong"))
        self.assertIn("official_url", self.probe()["reason"])

    def test_reviewed_link_requires_the_correct_destination_record(self):
        reply = self.article.replace('id="turn-1"', 'id="turn-2"').replace("Turn 1 · One", "Turn 2 · Two")
        reply = reply.replace("contribution/1", "contribution/2").replace(self.anchor, self.anchor+"2")
        link = '<a data-assertion="reviewed" href="part.html#turn-2">Reviewed reply</a>'
        question = self.article.replace("</article>", link + "</article>")
        self.set_page(question + reply)
        self.case["expected"]["reviewed_links"] = [{"assertion": "reviewed", "label": "Reviewed reply",
            "target": "part.html#turn-2", "heading": "Turn 2 · Two", "official_url": self.anchor+"2",
            "source_value_sha256": self.hash, "route_id": "contribution/2"}]
        self.assertEqual("pass", self.probe()["status"])
        self.set_page(question + reply.replace("contribution/2", "contribution/3"))
        self.assertIn("reviewed_links", self.probe()["reason"])
        self.set_page(question)
        self.assertIn("relationship target", self.probe()["reason"])

    def test_topic_recall_requires_distinct_in_range_turn_anchors(self):
        url = "https://hansard.parliament.uk/Commons/2026-11-24/debates/abc/Test"
        first, second = url + "#contribution-A", url + "#contribution-B"
        source = {"interval": ["2026-11-23", "2026-11-25"],
                  "literal_matches": [{"url": first}, {"url": second}]}
        result = score("\n".join([first, first, url, second.replace("11-24", "11-26")]), source)
        self.assertEqual([first], result["found"])
        self.assertEqual([second], result["missing"])
        self.assertFalse(result["all_literal_mentions_linked"])

    def test_range_can_fail_independently_of_the_day(self):
        key = self.directory + "records/ranges/a/b.json"
        self.routes[key] = (404, "text/plain", b"")
        result = self.probe("interval")
        self.assertEqual("range", result["stopped_at"])
        self.assertIn("404", result["reason"])
        self.assertEqual("pass", self.probe("day")["status"])

    def test_login_or_error_pages_and_missing_anchors_cannot_pass(self):
        self.set_page(self.article.replace(self.anchor, self.anchor.split("#")[0]))
        self.assertIn("citation_level", self.probe()["reason"])
        self.routes[self.index] = 200, "text/html", b"<h1>Sign in</h1>"
        self.assertIn("expected application/json", self.probe()["reason"])
        self.routes[self.day] = 503, "text/plain", b""
        self.assertEqual(503, self.probe("day")["hops"][-1]["status"])

    def test_changed_snapshot_index_or_passage_fails(self):
        self.set_page(self.article, snapshot="v2")
        self.assertIn("snapshot", self.probe()["reason"])
        self.set_page(self.article.replace(self.hash, "a"*64))
        self.assertIn("source_value_sha256", self.probe()["reason"])
        code, media, body = self.routes[self.index]
        self.routes[self.index] = code, media, body + b" "
        self.assertIn("digest", self.probe()["reason"])
        self.assertIn("pinned index", self.probe("context")["reason"])

    def test_cycle_scope_and_budgets(self):
        self.assertEqual(1, len(self.probe(requests=1)["hops"]))
        self.assertIn("byte limit", self.probe(byte_budget=20)["reason"])
        self.set_page('<nav><a rel="next" href="part.html">Next</a></nav>')
        self.assertIn("pagination cycle", self.probe()["reason"])
        for target, expected in [("https://example.invalid/x", "origin"),
                                 (self.origin+"/outside", "directory")]:
            self.routes[self.index] = 302, target, b""
            self.assertIn(expected, self.probe()["reason"])
            self.assertEqual(self.index, self.server.requests_seen[-1])


if __name__ == "__main__":
    unittest.main()
