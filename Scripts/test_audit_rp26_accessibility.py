import unittest
from audit_rp26_accessibility import Landmarks


class LandmarksTest(unittest.TestCase):
    def errors(self, body, title='<title>Record Picker</title>', lang='fr'):
        page = Landmarks()
        stylesheet = '<link rel="stylesheet" href="/assets/css/rp2026.css">'
        switch = '<a href="/en-gb/" hreflang="en-GB">English</a>'
        page.feed(f'<html lang="{lang}"><head>{title}{stylesheet}</head>{body}{switch}</html>')
        return page.errors()

    def test_correct_layout(self):
        body = '<body class="rp26"><a class="skip" href="#main">Aller au contenu</a><nav aria-label="Navigation"></nav><main id="main"><h1>Disques</h1></main></body>'
        self.assertEqual(self.errors(body), [])

    def test_broken_skip_and_missing_navigation_label_are_detected(self):
        body = '<body class="rp26"><a class="skip" href="#missing">Skip</a><nav></nav><main id="main"><h1>Records</h1></main></body>'
        errors = self.errors(body)
        self.assertIn('skip link does not target the main landmark', errors)
        self.assertIn('navigation landmark is not labelled', errors)

    def test_missing_language_switch_and_stylesheet_are_detected(self):
        page = Landmarks()
        page.feed('<html lang="en"><head><title>Records</title></head><body class="rp26"><a class="skip" href="#main">Skip</a><nav aria-label="Navigation"></nav><main id="main"><h1>Records</h1></main></body></html>')
        self.assertIn('missing language switch', page.errors())
        self.assertIn('missing current layout stylesheet', page.errors())

    def test_missing_title_and_duplicate_headings_are_detected(self):
        body = '<body class="rp26"><a class="skip" href="#main">Skip</a><nav aria-label="Navigation"></nav><main id="main"><h1>A</h1><h1>B</h1></main></body>'
        errors = self.errors(body, title='<title></title>')
        self.assertIn('missing page title', errors)
        self.assertIn('expected exactly one H1', errors)


if __name__ == '__main__':
    unittest.main()
