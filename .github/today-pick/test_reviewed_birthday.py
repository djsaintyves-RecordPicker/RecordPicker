import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import collect_today_pick_feed as c

class BirthdayPick(unittest.TestCase):
    now = datetime(2026, 12, 30, 10, tzinfo=timezone.utc)

    def test_scoped_to_publication_day(self):
        for hours in (-24, -2, 14, 365 * 24):
            self.assertEqual([], c.reviewed_birthday_picks(self.now + timedelta(hours=hours)))
        pick, = c.reviewed_birthday_picks(self.now)
        later, = c.reviewed_birthday_picks(self.now + timedelta(hours=8))
        self.assertEqual(pick, later)
        self.assertEqual(pick["eventDate"], "2026-12-30T12:00:00Z")

    def test_exact_album_even_without_wikimedia(self):
        with patch.object(c, "wikimedia_on_this_day_events", return_value=([], ["offline"])):
            doc, _ = c.collect(self.now, False, False, False)
        feed = c.builder.build_feed(doc, self.now, 36)
        event, = feed["events"]
        self.assertEqual(event["kind"], "birthday")
        self.assertEqual(event["artists"], ["Patti Smith"])
        self.assertEqual(event["albumTitles"], ["Horses"])
        self.assertIn("80 ans", event["headlineLocalizations"]["fr"])
        self.assertEqual(event["sourceKind"], "structuredDatabase")
        for country in ("FR", "US", "JP"):
            self.assertEqual(c.regional_document(doc, country)["events"], doc["events"])

    def test_prefer_album_to_generic_duplicate(self):
        event, = c.reviewed_birthday_picks(self.now)
        generic = dict(event, albumTitles=[], importance=0.56)
        for items in ([generic,event], [event,generic]):
            self.assertEqual([event], c.unique_events(items))
