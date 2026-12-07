import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from audit_preview_assets import verify_page, verify_hub, verify_asset


class PreviewTest(unittest.TestCase):
    def setUp(self):
        self.expected = {'assets/screenshots/v33/mac/carousel.webp': {}, 'assets/screenshots/v33/mac/crate.webp': {}}
        self.section = '<section id="mac-33-preview"><p class="mac33-label">Aperçu de Record Picker 3.3 sur Mac</p><img src="/assets/screenshots/v33/mac/carousel.webp"><img src="/assets/screenshots/v33/mac/crate.webp"></section>'

    def test_checksum_and_unverified_status_are_enforced(self):
        with TemporaryDirectory() as temporary:
            image = Path(temporary) / 'preview.webp'
            image.write_bytes(b'preview')
            info = {'stage': 'preview', 'version': '3.3', 'capture_verified': False, 'sha256': sha256(b'preview').hexdigest()}
            self.assertIsNone(verify_asset(image, info))
            image.write_bytes(b'changed')
            self.assertEqual(verify_asset(image, info), 'preview asset checksum mismatch')
            info['capture_verified'] = True
            self.assertEqual(verify_asset(image, info), 'invalid preview or verification status')

    def test_explicit_preview(self):
        self.assertEqual(verify_page(self.section, self.expected), [])

    def test_missing_preview_label_is_rejected(self):
        errors = verify_page(self.section.replace('Aperçu de Record Picker 3.3 sur Mac', 'Record Picker 3.3 disponible'), self.expected)
        self.assertIn('preview label missing or ambiguous', errors)

    def test_hub_requires_visible_preview_link(self):
        hub = '<article id="record-picker"><img src="/assets/screenshots/v33/mac/carousel.webp" alt="Preview of Record Picker 3.3 for Mac"><a href="/mac-app/#mac-33-preview">Preview of Record Picker 3.3 for Mac</a></article>'
        self.assertEqual(verify_hub(hub), [])
        self.assertIn('hub preview link is not visibly labelled', verify_hub(hub.replace('>Preview of Record Picker 3.3 for Mac</a>', '>Learn more</a>')))

    def test_image_outside_preview_is_rejected(self):
        markup = self.section + '<img src="/assets/screenshots/v33/mac/crate.webp">'
        self.assertIn('preview image used outside preview section', verify_page(markup, self.expected))


if __name__ == '__main__':
    unittest.main()
