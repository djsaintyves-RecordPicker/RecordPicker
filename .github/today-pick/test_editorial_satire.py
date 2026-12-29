import contextlib
import io
import json
import os
import unittest
from unittest.mock import patch
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape

import build_today_pick_feed as builder
import collect_today_pick_feed as collector
from test_collect_today_pick_feed import editorial_event


NOW = datetime(2026, 12, 28, 20, tzinfo=timezone.utc)
SUSPECT = "https://jenesaispop.com/2026/12/28/535879/taylor-swift-anuncia-colabo-con-bad-gyal-tras-ofrecerle-4-millones/"
GOOD = "https://jenesaispop.com/2026/12/28/535880/real-music-news/"
HEADLINE = "Taylor Swift anuncia colabo con Bad Gyal tras ofrecerle 4 millones"
SOURCE = collector.EditorialSource("Jenesaispop", "https://jenesaispop.com/feed/", 0.64)


def rss_item(url, title, labels=()):
    return (f"<item><title>{escape(title)}</title><link>{escape(url)}</link>"
            "<pubDate>Mon, 28 Dec 2026 14:32:36 GMT</pubDate>"
            + "".join(f"<category>{escape(label)}</category>" for label in labels)
            + "</item>")


def rss(*items):
    return ("<rss><channel>" + "".join(items) + "</channel></rss>").encode()


class EditorialSatireTests(unittest.TestCase):
    def test_exact_publisher_post_and_variants(self):
        for url in (SUSPECT, SUSPECT + "?utm_source=rss", SUSPECT.replace("jenesaispop.com", "www.jenesaispop.com"),
                    "https://jenesaispop.com/2026/12/28/535879"):
            self.assertTrue(collector.excluded_editorial_story(url, HEADLINE))
        self.assertFalse(collector.excluded_editorial_story(GOOD, HEADLINE))
        self.assertFalse(collector.excluded_editorial_story(SUSPECT.replace("jenesaispop.com", "another.example"), HEADLINE))

    def test_fresh_rss_excludes_exact_story_and_labels_but_keeps_real_news(self):
        payload = rss(rss_item(SUSPECT, HEADLINE),
                      rss_item(GOOD, "Real Artist announces album"),
                      rss_item("https://example.com/satirical", "Fake Artist announces tour", ["Inocentada"]),
                      rss_item("https://example.com/flagged", "[Satire] Fake Artist announces tour"),
                      rss_item("https://example.com/suffix", "Fake Artist announces tour (Poisson d’avril)"),
                      rss_item("https://example.com/ordinary", "Real Artist discusses April Fools jokes"))
        result = collector.parse_editorial_feed(payload, SOURCE, NOW)
        self.assertEqual([article["url"] for article in result], [GOOD, "https://example.com/ordinary"])

    def test_atom_category_term(self):
        payload = b'''<feed xmlns="http://www.w3.org/2005/Atom">
          <entry><title>Fake Artist announces tour</title><link href="https://example.com/false"/>
           <updated>2026-12-28T15:00:00Z</updated><category term="Satire"/></entry>
          <entry><title>Real Artist releases album</title><link href="https://example.com/true"/>
           <updated>2026-12-28T15:00:00Z</updated><category term="Music"/></entry>
        </feed>'''
        self.assertEqual([a["url"] for a in collector.parse_editorial_feed(payload, SOURCE, NOW)],
                         ["https://example.com/true"])

    def test_excluded_articles_never_count_toward_fresh_source_gate(self):
        class Resolver:
            def resolve(self, title, *args, **kwargs):
                return ["Real Artist"]
        health = {}
        events, _ = collector.editorial_events(NOW, [SOURCE], resolver=Resolver(),
                                              byte_fetcher=lambda *_: rss(rss_item(SUSPECT, HEADLINE)), health=health)
        self.assertEqual(events, [])
        self.assertEqual(collector.editorial_health_document(NOW, health)["contributingSources"], 0)
        health = {}
        events, _ = collector.editorial_events(NOW, [SOURCE], resolver=Resolver(),
                                              byte_fetcher=lambda *_: rss(rss_item(SUSPECT, HEADLINE),
                                                                          rss_item(GOOD, "Real Artist announces album")), health=health)
        self.assertEqual([event["sourceURL"] for event in events], [GOOD])
        self.assertEqual(collector.editorial_health_document(NOW, health)["contributingSources"], 1)

    def test_fallback_excludes_suspect_and_does_not_count_source(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "feed.json"
            suspect = editorial_event("suspect", SOURCE.name, NOW - timedelta(hours=5))
            suspect.update(sourceURL=SUSPECT, headline=HEADLINE)
            real = editorial_event("real", "Other Publisher", NOW - timedelta(hours=4))
            real["corroboratingSources"] = [{"name": SOURCE.name, "url": SUSPECT,
                                               "publishedAt": suspect["publishedAt"], "kind": "editorial"}]
            labelled = editorial_event("labelled", "Another Publisher", NOW - timedelta(hours=4))
            labelled["headline"] = "Satire: Example Artist announces tour"
            feed = builder.build_feed({"events": [suspect, real, labelled]}, NOW - timedelta(hours=1), 36)
            path.write_bytes(builder.encoded_feed(feed))
            events, counts, _ = collector.fallback_editorial_events(path, NOW, set(), 72)
            self.assertEqual([event["id"] for event in events], ["real"])
            self.assertEqual(events[0]["corroboratingSources"], [])
            self.assertEqual(counts, {"Other Publisher": 1})


    def test_suspect_fallback_cannot_satisfy_six_source_gate(self):
        with TemporaryDirectory() as folder:
            folder = Path(folder)
            path = folder / "feed.json"
            health_path = folder / "health.json"
            suspect = editorial_event("suspect", SOURCE.name, NOW - timedelta(hours=5))
            suspect.update(sourceURL=SUSPECT, headline=HEADLINE)
            fresh = [editorial_event(f"fresh-{i}", f"Publisher {i}", NOW) for i in range(5)]
            for i, event in enumerate(fresh):
                event["sourceURL"] = f"https://publisher{i}.org/music"
            valid = editorial_event("valid", SOURCE.name, NOW - timedelta(hours=4))
            valid["sourceURL"] = GOOD
            def run(prior_events):
                original = builder.encoded_feed(builder.build_feed(
                    {"events": prior_events}, NOW - timedelta(hours=1), 36))
                path.write_bytes(original)
                def collect(*args, **kwargs):
                    kwargs["editorial_health"].update({item["sourceName"]: {"status": "ok", "resolvedEvents": 1}
                                                       for item in fresh})
                    return {"events": fresh}, []
                argv = ["collector", "--output", str(path), "--fallback-feed", str(path),
                        "--health-output", str(health_path), "--minimum-editorial-sources", "6",
                        "--generated-at", NOW.isoformat()]
                with patch("sys.argv", argv), patch.dict(os.environ, {"TICKETMASTER_API_KEY": ""}), \
                        patch.object(collector, "collect", side_effect=collect), \
                        contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    try:
                        result = collector.main()
                    except SystemExit as exc:
                        result = exc.code
                return result, original, json.loads(health_path.read_text())
            code, original, health = run([suspect])
            self.assertEqual(code, 2)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(health["effectiveContributingSources"], 5)
            self.assertFalse(health["editorialSourceGatePassed"])
            code, _, health = run([suspect, valid])
            self.assertEqual(code, 0)
            self.assertEqual(health["effectiveContributingSources"], 6)
            self.assertTrue(health["editorialSourceGatePassed"])
            feed = json.loads(path.read_text())
            self.assertEqual(len(feed["events"]), 6)
            self.assertNotIn(SUSPECT, {item["sourceURL"] for item in feed["events"]})


if __name__ == "__main__":
    unittest.main()
