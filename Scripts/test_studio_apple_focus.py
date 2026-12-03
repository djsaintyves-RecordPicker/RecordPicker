import json
import unittest
from lxml import html
from studio_apple_focus import DATA, EN, FR, ROOT, insert_notice


class StudioAppleFocusTests(unittest.TestCase):
    def test_all_studio_pages_keep_direction_and_windows_download(self):
        manifest = json.loads((DATA / 'manifest.json').read_text())
        translations = json.loads((DATA / 'apple-focus.json').read_text())
        self.assertEqual(set(translations), set(manifest['locales']))
        for locale in manifest['locales']:
            route = 'apps/' if locale == 'en-US' else ('fr' if locale == 'fr-FR' else locale.lower()) + '/apps/'
            path = ROOT / route / 'index.html'
            source = path.read_text()
            doc = html.fromstring(source)
            with self.subTest(locale=locale):
                notice = doc.xpath('//*[@id="record-picker"]//p[contains(concat(" ",normalize-space(@class)," ")," rp-platform-direction ")]')
                self.assertEqual(len(notice), 1)
                self.assertEqual(notice[0].text_content(), translations[locale])
                self.assertEqual(insert_notice(source, translations[locale]), source)
                self.assertTrue(doc.xpath('//*[@id="record-picker"]//a[contains(@href,"apps.microsoft.com")]'))
                self.assertIn('Apple', translations[locale])
                self.assertIn('Windows', translations[locale])

    def test_authored_templates_keep_the_notice(self):
        templates = json.loads((DATA / 'templates.json').read_text())
        for name, copy in (('en-hub', EN), ('fr-hub', FR)):
            with self.subTest(template=name):
                self.assertEqual(insert_notice(templates[name], copy), templates[name])


if __name__ == '__main__':
    unittest.main()
