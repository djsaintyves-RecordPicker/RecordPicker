"""Trace published preview files without treating them as verified release captures."""
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'data/record-picker-preview-assets.json'
PAGES = (
    'index.html', 'fr/index.html', 'en-gb/index.html',
    'mac-app/index.html', 'fr/mac-app/index.html', 'en-gb/mac-app/index.html',
    'screenshots/index.html', 'fr/screenshots/index.html', 'en-gb/screenshots/index.html',
)


class PreviewSections(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.labels = []
        self.in_label = False
        self.label = ''
        self.sources = []
        self.outside_sources = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'section':
            if self.depth:
                self.depth += 1
            elif a.get('id') == 'mac-33-preview':
                self.depth = 1
        if self.depth and tag == 'p' and 'mac33-label' in a.get('class', '').split():
            self.in_label = True
            self.label = ''
        if tag == 'img':
            src = a.get('src', '').lstrip('/')
            if src.startswith('assets/screenshots/v33/mac/'):
                (self.sources if self.depth else self.outside_sources).append(src)

    def handle_data(self, data):
        if self.in_label:
            self.label += data

    def handle_endtag(self, tag):
        if tag == 'p' and self.in_label:
            self.in_label = False
            self.labels.append(' '.join(self.label.split()))
        if tag == 'section' and self.depth:
            self.depth -= 1


def verify_page(markup, expected):
    parser = PreviewSections()
    parser.feed(markup)
    errors = []
    if parser.outside_sources:
        errors.append('preview image used outside preview section')
    if set(parser.sources) != set(expected) or len(parser.sources) != len(expected):
        errors.append('preview section does not contain exactly the expected images')
    if len(parser.labels) != 1 or parser.labels[0] not in {
        'Aperçu de Record Picker 3.3 sur Mac', 'Preview of Record Picker 3.3 for Mac'
    }:
        errors.append('preview label missing or ambiguous')
    return errors


class HubPreview(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_card = False
        self.in_preview_link = False
        self.preview_link_text = ''
        self.images = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'article' and a.get('id') == 'record-picker':
            self.in_card = True
        if self.in_card and tag == 'img' and a.get('src', '').startswith('/assets/screenshots/v33/mac/'):
            self.images.append((a.get('src', '').lstrip('/'), a.get('alt', '')))
        if self.in_card and tag == 'a' and a.get('href', '').endswith('/mac-app/#mac-33-preview'):
            self.in_preview_link = True

    def handle_data(self, data):
        if self.in_preview_link:
            self.preview_link_text += data

    def handle_endtag(self, tag):
        if tag == 'a':
            self.in_preview_link = False
        if tag == 'article':
            self.in_card = False


def verify_hub(markup):
    parser = HubPreview()
    parser.feed(markup)
    errors = []
    if len(parser.images) != 1 or parser.images[0][0] != 'assets/screenshots/v33/mac/carousel.webp':
        errors.append('hub does not contain the expected preview image')
    elif not any(label in parser.images[0][1] for label in ('Aperçu de Record Picker 3.3', 'Preview of Record Picker 3.3')):
        errors.append('hub preview image lacks an explicit alt label')
    if not any(label in parser.preview_link_text for label in ('Aperçu de Record Picker 3.3', 'Preview of Record Picker 3.3')):
        errors.append('hub preview link is not visibly labelled')
    return errors


def verify_asset(file, info):
    if info.get('stage') != 'preview' or info.get('version') != '3.3' or info.get('capture_verified') is not False:
        return 'invalid preview or verification status'
    if not file.is_file() or sha256(file.read_bytes()).hexdigest() != info.get('sha256'):
        return 'preview asset checksum mismatch'
    return None


def audit():
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    expected = manifest['assets']
    alternates = manifest.get('alternate_assets', {})
    carousel = 'assets/screenshots/v33/mac/carousel.webp'
    user_capture = 'assets/screenshots/v33/mac/nia-archives-carousel-user-capture.png'
    errors = []
    for path, info in {**expected, **alternates}.items():
        file = ROOT / path
        issue = verify_asset(file, info)
        if issue:
            errors.append(f'{path}: {issue}')
    for relative in PAGES:
        page_assets = set(expected)
        if relative in ('fr/index.html', 'en-gb/index.html'):
            if user_capture not in alternates:
                errors.append(f'{relative}: missing user capture in manifest')
            page_assets.discard(carousel)
            page_assets.add(user_capture)
        errors.extend(f'{relative}: {issue}' for issue in verify_page((ROOT / relative).read_text(encoding='utf-8'), page_assets))
    hubs = ('apps/index.html', 'fr/apps/index.html', 'en-gb/apps/index.html')
    for relative in hubs:
        errors.extend(f'{relative}: {issue}' for issue in verify_hub((ROOT / relative).read_text(encoding='utf-8')))
    for path in ROOT.rglob('*.html'):
        relative = path.relative_to(ROOT).as_posix()
        if any(part.startswith('.') or part in {'node_modules', 'outputs', 'work'} for part in path.relative_to(ROOT).parts):
            continue
        if relative in PAGES or relative in hubs:
            continue
        if any('/' + asset in path.read_text(encoding='utf-8') for asset in {**expected, **alternates}):
            errors.append(f'{relative}: preview asset appears on an unreviewed page')
    if errors:
        raise SystemExit('\n'.join(errors))
    print(f'Preview trace: {len(expected) + len(alternates)} assets, {len(PAGES)} preview pages and {len(hubs)} studio cards; exact build of preview captures not independently verified')


if __name__ == '__main__':
    audit()
