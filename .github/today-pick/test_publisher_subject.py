import unittest
from collect_today_pick_feed import publisher_subject, MusicBrainzArtistResolver


class PublisherSubjectTests(unittest.TestCase):
    def test_scoped_formats(self):
        for source, title, artist in [
            ("DJ Mag", "Aphex Twin biography set for 2027 release", "Aphex Twin"),
            ("Stereogum", "Phoebe Bridgers Talks “New Songs”", "Phoebe Bridgers"),
            ("Musikexpress", "Phoebe Bridgers über alte Songs: „Musik“", "Phoebe Bridgers"),
        ]:
            with self.subTest(source=source):
                self.assertEqual(publisher_subject(source, title), artist)
                self.assertIsNone(publisher_subject("Other", title))

    def test_ambiguous_titles(self):
        for source, title in [
            ("DJ Mag", "Aphex Twin biography set for 2027 release?"),
            ("Musikexpress", "Mehr über neue Songs"),
            ("Stereogum", "News: Phoebe Bridgers Talks “Music”"),
            ("Stereogum", "The Singer Talks About Tours"),
        ]:
            self.assertIsNone(publisher_subject(source, title))

    def test_unknown_artist_is_not_credited(self):
        title = "Unknown Person Talks “Music”"
        resolver = MusicBrainzArtistResolver(json_fetcher=lambda _: {"artists": []}, delay_seconds=0)
        self.assertEqual(resolver.resolve(title, [publisher_subject("Stereogum", title)],
                                         include_headline_candidates=False), [])
