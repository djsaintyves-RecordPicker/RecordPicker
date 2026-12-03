"""Keep the Studio's Record Picker platform direction in its 50 locales."""
import json
import re
from html import escape
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/creator-hub'
EN = ('New development is dedicated to Apple devices. Record Picker for Windows '
      'remains available, and record collection synchronization is maintained.')
FR = ('Les nouveaux développements sont consacrés aux appareils Apple. Record Picker '
      'pour Windows reste disponible et la synchronisation des discothèques est maintenue.')
MARKER = 'rp-platform-direction'


def insert_notice(source, copy):
    # Keep Record Picker's structured availability accurate; Windows remains
    # distributed and Apple Watch stays part of the Apple ecosystem.
    source = source.replace('"operatingSystem":"iOS, iPadOS, macOS, Windows"',
                            '"operatingSystem":"iOS, iPadOS, watchOS, macOS, Windows"')
    source = source.replace('suite-experience.css?v=20261026-dark-canvas',
                            'suite-experience.css?v=20261203-apple-focus')
    pattern = r'(<article\b[^>]*\bid="record-picker"[^>]*>)(.*?)(</article>)'
    def card(match):
        body = re.sub(r'<p class="availability ' + MARKER + r'">.*?</p>', '', match[2], flags=re.S)
        availability = re.search(r'<p class="availability">.*?</p>', body, flags=re.S)
        if not availability:
            raise ValueError('Record Picker availability missing')
        note = '<p class="availability ' + MARKER + '">' + escape(copy) + '</p>'
        body = body[:availability.end()] + note + body[availability.end():]
        return match[1] + body + match[3]
    result, count = re.subn(pattern, card, source, count=1, flags=re.S)
    if count != 1:
        raise ValueError('Record Picker card missing')
    return result


def main():
    manifest = json.loads((DATA / 'manifest.json').read_text())
    translated = json.loads((DATA / 'apple-focus.json').read_text())
    for locale in manifest['locales']:
        path = ROOT / urlparse(next(u for u in manifest['pages']
            if u.endswith('/apps/') and u == ('https://recordpicker.app/apps/' if locale == 'en-US'
              else 'https://recordpicker.app/' + ('fr' if locale == 'fr-FR' else locale.lower()) + '/apps/'))).path.lstrip('/') / 'index.html'
        before = path.read_text()
        after = insert_notice(before, translated[locale])
        if after != before:
            path.write_text(after)
    template_path = DATA / 'templates.json'
    templates = json.loads(template_path.read_text())
    for name, copy in (('en-hub', EN), ('fr-hub', FR)):
        templates[name] = insert_notice(templates[name], copy)
    template_path.write_text(json.dumps(templates, ensure_ascii=False, indent=2) + '\n')
    print('Studio Record Picker direction updated in', len(manifest['locales']), 'locales.')


if __name__ == '__main__':
    main()
