"""Check the published snapshot and date rollovers without network access."""
import json
import re
import unittest
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

from album_calendar import PATHS, ROOT, SITE, load, render


class CalendarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = load()

    def test_nme(self):
        rows = json.loads((ROOT/'data/nme-2013.json').read_text())
        self.assertEqual(len(rows),500)
        self.assertEqual(len({r[3] for r in rows}),500)
        dates = {r[3]:r[0].isoformat() for group in self.items.values() for r in group}
        for stamp,artist,title,qid,link in rows:
            self.assertTrue(artist and title and link.startswith('https://en.wikipedia.org/wiki/'))
            self.assertEqual(dates.get(qid),stamp if len(stamp)==10 else None)
        for fr,base in enumerate(PATHS):
            pages = dict(render(self.items,date(2026,12,15),fr))
            index = pages[base+'nme-2013/index.html']
            for stamp,_,_,qid,_ in rows:
                self.assertIn('id="'+qid+'"',index)
                if qid in dates:
                    path = base+stamp[5:7]+'/'
                    self.assertIn('href="'+path+'#'+qid+'"',index)
                    self.assertIn('id="'+qid+'"',pages[path+'index.html'])

    def test_calendar(self):
        self.assertEqual(len(self.items), 366)
        for fr, base in enumerate(PATHS):
            home = (ROOT / base.strip('/') / 'index.html').read_text()
            day = date.fromisoformat(re.search(r'<!-- daily ([0-9-]+) -->', home)[1])
            for path, body in render(self.items, day, fr):
                self.assertEqual((ROOT / path[1:]).read_text(), body, path)
                if path.endswith('.html'):
                    schema = json.loads(re.search(r'application/ld\+json">(.*?)</script>',body)[1])
                    self.assertEqual(schema['url'], SITE+path[:-10])
                    self.assertIn('type="application/rss+xml"',body)
                    self.assertEqual(body.count('<h1>'),1)
                    self.assertEqual(len(re.findall('id="Q[0-9]+"',body)),len(schema['mainEntity']['itemListElement']))
                    for r in schema['mainEntity']['itemListElement']:
                        self.assertIn('id="'+urlparse(r['item']['url']).fragment+'"',body)

    def test_rolling_window(self):
        for day in (date(2027,1,1),date(2028,2,29),date(2027,3,1),date(2027,3,29),date(2027,10,31)):
            for fr,base in enumerate(PATHS):
                pages=dict(render(self.items,day,fr))
                feed=ET.fromstring(pages[base+'feed.xml'])
                entries=feed.findall('channel/item')
                self.assertEqual(len(entries),len(set(r.findtext('guid') for r in entries)))
                dates=[parsedate_to_datetime(r.findtext('pubDate')).date() for r in entries]
                self.assertEqual(dates,sorted(dates,reverse=True))
                self.assertEqual(set(dates),{day-timedelta(days=i) for i in range(14)})
                for entry in entries:
                    link=urlparse(entry.findtext('link'))
                    self.assertIn('id="'+link.fragment+'"',pages[link.path+'index.html'])


if __name__=='__main__':
    unittest.main()
