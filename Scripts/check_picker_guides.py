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

RP_GROUPS={'picks':[1,2,3], 'journey':[4,5], 'pressing':[6,7,8], 'discogs':[9,10,11],
           'catalogue':[12,13], 'listen':[14,17,19], 'backup':[15,16,18], 'access':[20]}

def record_guide(locale):
    return ROOT / {'fr-FR':'fr','en-US':''}.get(locale,locale.lower()) / 'record-picker/guides/index.html'

def check_record(locales):
    paths={record_guide(l) for l in locales}
    assert len(paths)==50
    state=ROOT/'data/apple-rollout.json'
    live=json.loads(state.read_text()).get('record-picker',[]) if state.exists() else []
    live36=json.loads(state.read_text()).get('record-picker-3.6',{}) if state.exists() else {}
    for path in paths:
        raw=path.read_text()
        assert raw.count('id="rp-36"')==int(bool(live36)),path
        ids=re.findall(r'data-rp36-use="([0-9]+)"',raw)
        assert sorted(ids)==sorted(live36),path
        assert raw.count('id="rp-guide"')==1 and raw.count('data-rp-plans')==1,path
        for key,ids in RP_GROUPS.items():
            group=re.search(r'<details id="rp-'+key+r'" data-uses="([0-9 ]+)"[^>]*>(.*?)</details>',raw,re.S)
            assert group and list(map(int,group[1].split()))==ids and len(group[2])>65,(path,key)
        assert raw.count('id="rp-35"')==int(bool(live)), path
        if live:
            for ids in ['21','22','23 24']:
                assert raw.count('data-rp-use="'+ids+'"')==1,path
    print('Record Picker 50 guides verified')

def check():
    locales = json.loads((ROOT/'data/apple-launch-copy.json').read_text())
    assert len(locales)==50
    check_record(locales)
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
                assert raw.count('id="included"')==1 and 'data-meal-catalogue="1.2"' in raw, path
            elif 'BOOK PICKER · 1.1' in raw:
                assert raw.count('id="import-11"')==1 and 'data-bp11' in raw, path
            else:
                assert 'id="import-11"' not in raw, path
        print(app, len(locales), 'locales,',len(paths),'pages verified')

if __name__=='__main__':
    check()
