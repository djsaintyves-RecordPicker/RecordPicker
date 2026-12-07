#!/usr/bin/env python3
"""Check accessible landmarks on the current Record Picker page layout."""
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Landmarks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.modern = False
        self.language = None
        self.main_ids = []
        self.skip_targets = []
        self.navigation_labels = []
        self.language_switches = []
        self.stylesheets = []
        self.headings = 0
        self.title = False
        self.in_title = False
        self.title_text = ''

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'html':
            self.language = a.get('lang')
        if tag == 'body':
            self.modern = 'rp26' in a.get('class', '').split()
        if tag == 'main':
            self.main_ids.append(a.get('id'))
        if tag == 'a' and 'skip' in a.get('class', '').split():
            self.skip_targets.append(a.get('href'))
        if tag == 'a' and a.get('hreflang') and a.get('href'):
            self.language_switches.append((a['hreflang'], a['href']))
        if tag == 'link' and a.get('rel') == 'stylesheet':
            self.stylesheets.append(a.get('href', ''))
        if tag == 'nav':
            self.navigation_labels.append(a.get('aria-label') or a.get('aria-labelledby'))
        if tag == 'h1':
            self.headings += 1
        if tag == 'title':
            self.in_title = True

    def handle_data(self, data):
        if self.in_title:
            self.title_text += data

    def handle_endtag(self, tag):
        if tag == 'title':
            self.in_title = False
            self.title = bool(self.title_text.strip())

    def errors(self):
        if not self.modern:
            return []
        problems = []
        if not self.language:
            problems.append('missing document language')
        if not self.title:
            problems.append('missing page title')
        if len(self.main_ids) != 1 or not self.main_ids[0]:
            problems.append('expected one identified main landmark')
        elif '#' + self.main_ids[0] not in self.skip_targets:
            problems.append('skip link does not target the main landmark')
        if not self.language_switches:
            problems.append('missing language switch')
        if not any(href.startswith('/assets/css/rp2026.css') for href in self.stylesheets):
            problems.append('missing current layout stylesheet')
        if self.headings != 1:
            problems.append('expected exactly one H1')
        if not self.navigation_labels or not all(self.navigation_labels):
            problems.append('navigation landmark is not labelled')
        return problems


def audit():
    count = 0
    errors = []
    for path in ROOT.rglob('*.html'):
        if any(part in {'node_modules', 'outputs', 'work'} or part.startswith('.') for part in path.relative_to(ROOT).parts):
            continue
        page = Landmarks()
        page.feed(path.read_text(encoding='utf-8'))
        if not page.modern:
            continue
        count += 1
        errors.extend(f'{path.relative_to(ROOT)}: {error}' for error in page.errors())
    if not count:
        errors.append('no current Record Picker pages were checked')
    if errors:
        raise SystemExit('\n'.join(errors))
    print(f'Current Record Picker layout: accessible landmarks checked on {count} pages')


if __name__ == '__main__':
    audit()
