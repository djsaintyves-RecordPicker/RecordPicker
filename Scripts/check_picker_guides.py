"""Check static guides for the 50 Apple locales, including shared regional pages."""
from pathlib import Path
import re, json, html

ROOT = Path(__file__).resolve().parents[1]
GROUPS = {
    'meal-picker': {'choosing':[1,2,8], 'daily':[3,4,5,6], 'collection':[7,9,10,11],
                    'planning':[12,15], 'shopping':[13,14], 'sharing':[16,17], 'devices':[18,19]},
    'book-picker': {'reading':[1,2,3,5], 'filters':[4,6,14], 'shelves':[7,8,15],
                    'catalogue':[9,10,11], 'backup':[16,17], 'devices':[18,19,20]}
}

def route(app, locale):
    lang = locale.split('-')[0]
    if lang in ('fr','en'):
        if app == 'book-picker':
            return ROOT/app/lang/'index.html'
        locale = {'fr':'fr-FR','en':'en-GB'}[lang]
    return ROOT/app/f'about-{locale}.html'

def check():
    locales = json.loads((ROOT/'data/apple-launch-copy.json').read_text())
    assert len(locales)==50
    for app, groups in GROUPS.items():
        paths = {route(app,loc) for loc in locales}
        assert len(paths)==46
        for path in paths:
            raw = path.read_text()
            assert raw.count('id="guide"')==1, path
            for key, ids in groups.items():
                match = re.search(r'<details id="'+key+r'" data-uses="([0-9 ]+)"[^>]*>(.*?)</details>',raw,re.S)
                assert match and list(map(int,match[1].split()))==ids, (path,key)
                block = html.unescape(re.sub('<[^>]*>',' ',match[2]))
                assert len(block.strip())>20 and '<p>' in match[2], (path,key)
                if app=='book-picker':
                    for term in {'backup':['JSON'],'catalogue':['ISBN','CSV','BookBuddy'],'devices':['Apple Watch','iCloud']}.get(key,[]):
                        assert term in block, (path,key,term)
            if app=='meal-picker':
                assert raw.count('id="included"')==1 and 'data-meal-catalogue="1.1"' in raw, path
            elif 'BOOK PICKER · 1.1' in raw:
                assert raw.count('id="import-11"')==1 and 'data-bp11' in raw, path
            else:
                assert 'id="import-11"' not in raw, path
        print(app, len(locales), 'locales,',len(paths),'pages verified')

if __name__=='__main__':
    check()
