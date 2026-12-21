import unittest
from unittest.mock import Mock
import collect_today_pick_feed as feed

class HeadlineCredits(unittest.TestCase):
    def test_plural_possessive_title(self):
        for title in ("Stray Kids’ “Moon” returns", "Watch: The Beatles' 'Rain' turns sixty", 'The Smiths’ "Hand"'):
            with self.subTest(title=title):
                self.assertEqual(feed.headline_subject_candidates(title), [title.split('’')[0] if '’' in title else 'The Beatles'])

    def test_unrelated_titles_do_not_grant_credit(self):
        for title in ('Fans’ “Moon”', 'Artists’ “Moon”', 'Is this Stray Kids’ “Moon”?', 'News: Stray Kids’ “Moon”', 'Stray Kids’ US dates'):
            with self.subTest(title=title):
                self.assertNotIn('Stray Kids',feed.headline_subject_candidates(title))
                self.assertNotIn('Fans',feed.headline_subject_candidates(title))
                self.assertNotIn('Artists',feed.headline_subject_candidates(title))

    def test_obituary_requires_leading_subject_and_delimiter(self):
        self.assertEqual(feed.headline_subject_candidates('La mort de Jean Exemple, compositeur'),['Jean Exemple'])
        self.assertEqual(feed.headline_subject_candidates('La mort d’Alice Exemple, pianiste'),['Alice Exemple'])
        self.assertNotIn('Jean Exemple',feed.headline_subject_candidates('Après la mort de Jean Exemple, ses fans'))
        self.assertNotIn('Jean Exemple',feed.headline_subject_candidates('La mort de Jean Exemple ?'))

    def test_no_unverified_match(self):
        resolver=feed.MusicBrainzArtistResolver(json_fetcher=Mock(return_value={'artists':[]}), delay_seconds=0)
        self.assertEqual(resolver.resolve('Stray Kids’ “Moon” returns'),[])
        self.assertEqual(resolver.resolve('La mort de Jean Exemple, compositeur'),[])
