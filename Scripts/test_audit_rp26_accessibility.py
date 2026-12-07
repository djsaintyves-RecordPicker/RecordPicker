import unittest
from audit_rp26_accessibility import Landmarks


class LandmarksTest(unittest.TestCase):
    def errors(self, body, title='<title>Record Picker</title>', lang='fr'):
        page = Landmarks()
        page.feed(f'<html lang="{lang}"><head>{title}</head>{body}</html>')
        return page.errors()

    def test_correct_layout(self):
        body = '<body class="rp26"><a class="skip" href="#main">Aller au contenu</a><nav aria-label="Navigation"></nav><main id="main"><h1>Disques</h1></main></body>'
        self.assertEqual(self.errors(body), [])

    def test_broken_skip_and_missing_navigation_label_are_detected(self):
        body = '<body class="rp26"><a class="skip" href="#missing">Skip</a><nav></nav><main id="main"><h1>Records</h1></main></body>'
        errors = self.errors(body)
        self.assertIn('skip link does not target the main landmark', errors)
        self.assertIn('navigation landmark is not labelled', errors)

    def test_missing_title_and_duplicate_headings_are_detected(self):
        body = '<body class="rp26"><a class="skip" href="#main">Skip</a><nav aria-label="Navigation"></nav><main id="main"><h1>A</h1><h1>B</h1></main></body>'
        errors = self.errors(body, title='<title></title>')
        self.assertIn('missing page title', errors)
        self.assertIn('expected exactly one H1', errors)


if __name__ == '__main__':
    unittest.main()
