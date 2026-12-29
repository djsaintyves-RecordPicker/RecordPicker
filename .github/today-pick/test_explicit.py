import unittest
from collect_today_pick_feed import explicit_subjects as subjects

class Explicit(unittest.TestCase):

    def test_biography(self):
        self.assertEqual(subjects('The Quietus', 'White Rabbit Announce Nina Simone Biography for 2028'), ['Nina Simone'])

    def test_duo(self):
        self.assertEqual(subjects('Le Monde Musiques', 'Depuis la sortie de « X », le duo français Air se place en tête'), ['Air'])

    def test_quote(self):
        self.assertEqual(subjects('Rolling Stone France', 'Pour Kate Bush, Peter Gabriel est « génial »'), ['Peter Gabriel', 'Kate Bush'])

    def test_chart(self):
        self.assertEqual(subjects('The Music Universe', 'Dua Lipa, Kate Bush top SoundExchange’s 2025 year-end chart'), ['Dua Lipa', 'Kate Bush'])

    def test_mentions(self):
        for (publisher, title) in [('The Quietus', 'White Rabbit Announce Tour With Air'), ('The Music Universe', 'Air reacts to SoundExchange’s 2025 year-end chart'), ('Rolling Stone France', 'Pour Air, tout est « fini »'), ('BBC Music', 'Pour Kate Bush, Peter Gabriel est « génial »')]:
            self.assertEqual(subjects(publisher, title), [])

    def test_publisher(self):
        from collect_today_pick_feed import publisher_key
        self.assertEqual(publisher_key('rollingstone.fr'), publisher_key('rollingstone.com'))
        self.assertNotEqual(publisher_key('thequietus.com'), publisher_key('rollingstone.com'))

    def test_music(self):
        self.assertEqual(subjects('Rolling Stone Music', 'Example Artist Likens Their Viral Hit ‘Song’ to Thunder'), ['Example Artist'])
        self.assertEqual(subjects('Consequence', 'Local Airport Rejects Example Artist Renaming Despite 8,000 Petition Signatures'), ['Example Artist'])
