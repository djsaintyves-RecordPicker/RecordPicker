"""Publish only the three configured Apple releases. No ASC key or unpublished metadata."""
from functools import lru_cache
import record_36
import concurrent.futures, datetime, html, json, os, re, subprocess, sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
APPS = {
    'record-picker': ('6780422305', 'Yves-Durand.RecordPicker', '3.5'),
    'meal-picker': ('6823270770', 'app.mealpicker.prototype', '1.2'),
    'book-picker': ('6826948524', 'app.bookpicker.ios', '1.1'),
}
PLATFORMS = ('iPhone', 'Mac')
COPY = json.loads((ROOT/'data/apple-launch-copy.json').read_text())
STATE = ROOT/'data/apple-rollout.json'

def require(ok, message):
    if not ok:
        raise ValueError(message)

def url(app, platform):
    return 'https://apps.apple.com/fr/app/id' + APPS[app][0] + ('?platform=mac' if platform=='Mac' else '')

def parse(raw, app, platform):
    identifier, bundle, target = APPS[app]
    src = re.search(r'<script[^>]*id="serialized-server-data"[^>]*>(.*?)</script>', raw, re.S)
    require(src, 'Apple product data missing')
    page = json.loads(src[1])['data'][0]
    intent, data = page['intent'], page['data']
    offer = data['lockup']['offerDisplayProperties']
    require(intent['storefront']=='fr' and intent['id']==identifier and offer['adamId']==identifier
            and offer['bundleId']==bundle and not data.get('isIncomplete'), 'Store or app mismatch')
    active = [p['action']['title'] for p in data['webNavigation']['platforms'] if p.get('isActive')]
    require(active==[platform] and ('mac' if platform=='Mac' else 'phone') in data['appPlatforms'], 'Platform mismatch')
    require(offer['titles']['standard'] in ('Obtenir','Ouvrir','Get','Open'), 'No live download offer')
    latest = data['shelfMapping'].get('mostRecentVersion')
    if not latest and app=='book-picker':
        return None  # The initial 1.0.0 listing has no update history.
    label = latest['items'][0]['primarySubtitle']
    version = re.fullmatch(r'Version\s+([0-9]+\.[0-9]+(?:\.[0-9]+)?)', label)
    require(version, 'Unrecognised current release')
    if platform=='iPhone' and (app!='record-picker' or record_36.VERSION.fullmatch(version[1])):
        require('pad' in data['appPlatforms'], 'Check iPad support for this release')
    return version[1]

def fetch(app, platform):
    req = Request(url(app,platform), headers={'User-Agent':'Mozilla/5.0 (compatible; PickerSiteReleaseCheck/1.0)','Accept-Language':'fr-FR'})
    with urlopen(req, timeout=35) as response:
        require(response.status==200 and urlsplit(response.url).hostname=='apps.apple.com','Apple response')
        return parse(response.read().decode(),app,platform)

def write(path, content):
    if path.read_text()!=content:
        path.write_text(content)

def dump(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')

def card_path(locale):
    return ROOT / {'fr-FR':'fr','en-US':''}.get(locale,locale.lower()) / 'apps/index.html'

@lru_cache(maxsize=1)
def book_notes(raw):
    notes=json.loads(raw)
    require(isinstance(notes,dict) and set(notes)==set(COPY) and len(notes)==50,'Book Picker locales')
    for locale,line in notes.items():
        require(isinstance(line,str) and all(t in line for t in ('JSON','CSV','ISBN'))
                and '<' not in line and len(line)>90,'Book Picker copy '+locale)
        if locale.startswith(('fr-','en-')):
            require(line==notes['fr-FR' if locale.startswith('fr-') else 'en-GB'],'Shared Book Picker page '+locale)
    return notes

def book_notice(content, anchor, locale, platforms, card=False):
    tag='details' if card else 'p'
    content=re.sub(f'<{tag} data-bp11=""(?: id="import-11")?>.*?</{tag}>', '',content,flags=re.S)
    label='<bdi dir="ltr">Book Picker 1.1 · '+platforms+'</bdi>'
    line=html.escape(book_notes(os.environ['BOOK_PICKER_11_COPY'])[locale])
    notice=('<details data-bp11=""><summary>'+label+'</summary><p>'+line+'</p></details>' if card
            else '<p data-bp11=""><strong>'+label+'</strong><br>'+line+'</p>')
    require(content.count(anchor)==1,'Book Picker placement '+locale)
    return content.replace(anchor,anchor+notice,1)

def update_cards(app, platforms):
    require(len(COPY)==50, 'Unexpected catalogue')
    target=APPS[app][2]
    full=platforms=='iPhone · iPad · Mac'
    for locale, line in COPY.items():
        path=card_path(locale)
        raw=path.read_text()
        match=re.search(r'<article[^>]*id="'+app+r'".*?</article>',raw,re.S)
        require(match, str(path))
        block=match[0]
        badge='<p data-apple-live="'+app+'">'+target+' · '+platforms+'</p>'
        block=re.sub(r'<p data-apple-live="[^"]+">.*?</p>', '',block)
        if app=='book-picker' and not full:
            other='Mac' if 'iPhone' in platforms else 'iPhone · iPad'
            block=re.sub(r'<p data-book-release>.*?</p>',f'<p data-book-release>1.0.0 · {other}</p>',block)
        if app=='record-picker' and not full:
            ios='3.5' if 'iPhone' in platforms else '3.3'
            mac='3.5' if 'Mac' in platforms else '3.3'
            block=block.replace('iOS · 3.3 / Mac · 3.3',f'iOS · {ios} / Mac · {mac}')
        if app=='record-picker' and full:
            block,count=re.subn(r'<details[^>]*data-rp-ios-update="[^"]+".*?</details>',
                '<details class="project-update" data-rp-ios-update="3.5"><summary>3.5 · iPhone / iPad / Mac</summary><p class="release-note"><strong>Record Picker 3.5</strong> · '+html.escape(line)+'</p></details>',block,flags=re.S)
            require(count==1,'RP card '+locale)
            block=re.sub(r'(<p class="availability windows-public-version">).*?</p>',r'\g<1>iOS · 3.5 / Mac · 3.5</p>',block)
        elif app=='book-picker' and full:
            block=re.sub(r'<p data-book-release>.*?</p>', '<p data-book-release>1.1 · iPhone · iPad · Mac · App Store</p>',block)
        else:
            block=block.replace('<div class="unified-meta">','<div class="unified-meta">'+badge,1)
        if app=='book-picker':
            block=book_notice(block,'<div class="unified-meta">',locale,platforms,True)
        require(target in block and (full or badge in block), 'Missing card version '+locale)
        write(path,raw[:match.start()]+block+raw[match.end():])

MEAL_IMPORT='meal-picker-import-1.2'
MEAL_CATALOGUE=json.loads((ROOT/'data/meal-12-catalogue.json').read_text())

def meal_notes():
    notes=json.loads(os.environ['MEAL12_COPY'])
    require(isinstance(notes,dict) and set(notes)==set(COPY) and len(notes)==50,'Meal Picker locales')
    for locale,line in notes.items():
        require(isinstance(line,str) and all(t in line for t in ('30','15','Instagram','\n\n'))
                and line.split('\n\n')[0]==MEAL_CATALOGUE[locale] and '<' not in line and len(line)>90,'Meal Picker copy '+locale)
    return notes

def meal(platforms, imports=''):
    pages=sorted((ROOT/'meal-picker').glob('*.html'))
    require(len(pages)==51,'Meal Picker page coverage')
    require(set(MEAL_CATALOGUE)==set(COPY) and len(COPY)==50,'Meal Picker catalogue')
    notes=meal_notes() if imports else {}
    # When the private copy is unavailable, preserve only previously published text.
    status='Meal Picker 1.2 · '+platforms
    for p in pages:
        s=p.read_text()
        locales=iter(['fr-FR','en-GB'] if p.name=='index.html' else [p.stem.split('-',1)[1]])
        def render(match):
            locale=next(locales)
            copy=html.escape(MEAL_CATALOGUE[locale])
            if imports is None:
                marker='<br><br><bdi data-meal-import '
                if marker in match[0]:
                    copy+=marker+match[0].split(marker,1)[1][:-4]
            elif imports:
                copy+='<br><br><bdi data-meal-import dir="ltr">'+imports+'</bdi><br>'
                copy+=html.escape(notes[locale].split('\n\n',1)[1])
            return match[1]+'<strong><bdi dir="ltr">'+status+'</bdi></strong><br>'+copy+'</p>'
        s,n=re.subn(r'(<p data-meal-catalogue="1\.2"(?: id="included")?>).*?</p>',render,s)
        require(n==(2 if p.name=='index.html' else 1),str(p))
        if platforms=='iPhone · iPad · Mac':
            s=s.replace('Dans la version 1.0.3, ajoutez vos propres plats pour lancer un tirage. Les deux farces fournies sont des préparations de base exclues des tirages.', 'Ajoutez vos propres plats aux recettes fournies. Les deux farces sont des préparations de base exclues des tirages.')
            s=s.replace('In version 1.0.3, add your own dishes before spinning the wheel. The two included stuffing recipes are components and do not enter the draw.', 'Add your own dishes to the included recipes. The two stuffing recipes are components and do not enter the draw.')
            s=s.replace('<p>La version 1.0.3 inclut deux recettes de farce originales d’Yves et leurs traductions.</p>','')
            s=s.replace('<p>Version 1.0.3 includes two original stuffing recipes by Yves and their translations.</p>','')
            require('1.0.3' not in s,str(p))
        write(p,s)

def book(platforms):
    pages=sorted((ROOT/'book-picker').glob('about-*.html'))+[ROOT/'book-picker'/lang/'index.html' for lang in ['fr','en']]
    require(len(pages)==46,'Book Picker page coverage')
    for p in pages:
        s=p.read_text()
        s,n=re.subn('BOOK PICKER · [^<]+','BOOK PICKER · 1.1 · '+platforms,s)
        require(n==1,str(p))
        locale={'fr':'fr-FR','en':'en-GB'}.get(p.parent.name,p.stem.removeprefix('about-'))
        s=book_notice(s,'</h1>',locale,platforms)
        camera,cloud,trial,filters,daily=json.loads((ROOT/'data/book-11-conditions.json').read_text())[locale]
        s,n=re.subn(r'(<details id="filters" [^>]+><summary>.*?</summary>).*?</details>',lambda m:m[1]+'<p>'+html.escape(filters)+'</p></details>',s,flags=re.S)
        require(n==1,'Book Picker filters '+locale)
        s=s.replace('une suggestion stable pour la journée','la suggestion du jour').replace('a stable daily suggestion','the daily suggestion')
        sections=[('catalogue',[camera]),('devices',[cloud,trial])]
        if daily: sections.append(('reading',[daily]))
        for section,extras in sections:
            def qualify(m):
                body=re.sub(r'<p data-bp-condition>[^<]*</p>','',m[1])
                parts=body.split('</p>')
                require(len(parts)>len(extras),'Book Picker conditions '+locale+' '+section)
                for i,text in enumerate(reversed(extras),2):
                    parts[-i]+='</p><p data-bp-condition>'+html.escape(text)
                return '</p>'.join(parts)+'</details>'
            s,count=re.subn(r'(<details id="'+section+r'" [^>]+>.*?)</details>',qualify,s,flags=re.S)
            require(count==1,'Book Picker section '+locale+' '+section)

        s=s.replace('<p data-bp11="">','<p data-bp11="" id="import-11">')
        if platforms=='iPhone · iPad · Mac':
            s=s.replace('"softwareVersion": "1.0.0"','"softwareVersion": "1.1"')
            require('"softwareVersion": "1.1"' in s,str(p))
        write(p,s)

@lru_cache(maxsize=1)
def record_copy(raw):
    import base64, gzip
    notes=json.loads(gzip.decompress(base64.b64decode(raw.strip(),validate=True)))
    require(isinstance(notes,dict) and set(notes)==set(COPY) and len(notes)==50,'Record Picker locales')
    for locale,parts in notes.items():
        require(isinstance(parts,list) and len(parts)==5 and all(isinstance(s,str) and s.strip() and '<' not in s for s in parts)
                and 'Discogs' in parts[0] and 'Pro' in parts[2], 'Record Picker copy '+locale)
    return notes

# Localized Side A label from Record Picker 3.5 (181).
RP35_SIDE_A={
    "ar-SA": "الجانب A",
    "bn-BD": "পাশ A",
    "ca": "Cara A",
    "cs": "Strana A",
    "da": "Side A",
    "de-DE": "Seite A",
    "el": "Πλευρά Α",
    "en-AU": "Side A",
    "en-CA": "Side A",
    "en-GB": "Side A",
    "en-US": "Side A",
    "es-ES": "Cara A",
    "es-MX": "Cara A",
    "fi": "A-puoli",
    "fr-CA": "Face A",
    "fr-FR": "Face A",
    "gu-IN": "બાજુ A",
    "he": "צד א׳",
    "hi": "साइड A",
    "hr": "Strana A",
    "hu": "A oldal",
    "id": "Sisi A",
    "it": "Lato A",
    "ja": "A面",
    "kn-IN": "ಸೈಡ್ A",
    "ko": "A면",
    "ml-IN": "വശം A",
    "mr-IN": "बाजू A",
    "ms": "Sisi A",
    "nl-NL": "Kant A",
    "no": "Side A",
    "or-IN": "ପାର୍ଶ୍ୱ A",
    "pa-IN": "ਸਾਈਡ A",
    "pl": "Strona A",
    "pt-BR": "Lado A",
    "pt-PT": "Lado A",
    "ro": "Fața A",
    "ru": "Сторона A",
    "sk": "Strana A",
    "sl-SI": "Stran A",
    "sv": "Sida A",
    "ta-IN": "வட்டு பக்கம் A",
    "te-IN": "వైపు A",
    "th": "ด้าน A",
    "tr": "A Yüzü",
    "uk": "Сторона A",
    "ur-PK": "سائیڈ A",
    "vi": "Mặt A",
    "zh-Hans": "A 面",
    "zh-Hant": "A 面"
}

def record_35_access(s, locale):
    # Free includes journeys and pressing metadata. Keep the online photo search separate.
    journey='<details id="rp-journey" data-uses="4 5"><summary>'
    pressing='<details id="rp-pressing" data-uses="6 7 8">'
    if journey+'Pro · ' in s:
        s=s.replace(journey+'Pro · ',journey,1)
        title=s.split(journey,1)[1].split('</summary>',1)[0]
        # Performer lookup belongs to the collection graph on Mac and iPad.
        graph_name=title.rsplit(' · ',1)[-1]
        catalogue='<details id="rp-catalogue" data-uses="12 13">'
        if catalogue in s:
            before,rest=s.split(catalogue,1)
            group,after=rest.split('</details>',1)
            fields,search=group.rsplit('<p>',1)
            scope='<strong>Mac · iPad · '+graph_name+'</strong> · '
            s=before+catalogue+fields+'<p>'+scope+search+'</details>'+after
        # Replace the old Pro introduction, keeping local listening examples.
        sections=s.split('<h3>')
        if len(sections)==7 and sections[4].endswith('</p>'):
            head,body=sections[4].split('</h3>',1)
            prefix=re.match(r'^4[.、]?\s*',head)
            examples,graph=body.rsplit('<p>',1)
            # Retain the localized graph description, omit the obsolete plan claim.
            graph=re.split(r'(?<=[。.!।۔])| สถิติขั้นสูง',graph,1)[0]
            sections[4]=(prefix[0] if prefix else '')+title+'</h3>'+examples+'<p>'+graph+'</p>'
            s='<h3>'.join(sections)
    if pressing in s:
        before,rest=s.split(pressing,1)
        group,after=rest.split('</details>',1)
        if '<p>Pro · ' in group:
            group=group.replace('<p>Pro · ','<p>',1)
            parts=group.split('<p>')
            # Local photos and cropping are available without the online Pro search.
            photo=parts[-2].removesuffix('</p>')
            fixes={
                'or-IN':'ରେକର୍ଡର A ଓ B ପାର୍ଶ୍ୱର ମଝି ଲେବଲ୍‌ର ଫଟୋ ଯୋଡ଼ନ୍ତୁ ଏବଂ ଆବଶ୍ୟକ ଅନୁସାରେ କାଟନ୍ତୁ।',
                'te-IN':'రికార్డు A, B వైపుల మధ్యలో ఉన్న లేబుళ్ల ఫోటోలను జోడించి, అవసరమైన మేరకు కత్తిరించండి.',
                'fr-FR':'Ajoutez vos photos des macarons des faces A et B et ajustez le cadrage avec Free ou Pro. La recherche de photos en ligne nécessite Pro.',
                'fr-CA':'Ajoutez vos photos des macarons des faces A et B et ajustez le cadrage avec Free ou Pro. La recherche de photos en ligne nécessite Pro.',
            }
            if locale in fixes:
                photo=fixes[locale]
            elif locale.startswith('en-'):
                photo='Add and crop your own photos of the labels on sides A and B with Free or Pro. Searching online for photos requires Pro.'
            elif 'Pro' in photo:
                photo=re.split(r'(?<=[。.!।۔])\s*| ฟีเจอร์',photo,1)[0]
            parts[-2]=photo+'</p>'
            parts[-1]='<strong>'+html.escape(RP35_SIDE_A[locale])+'</strong> · '+parts[-1]
            group='<p>'.join(parts)
        s=before+pressing+group+'</details>'+after
    return s


def record_guides(platforms):
    full=platforms=='iPhone · iPad · Mac'
    for locale,parts in record_copy(os.environ['RP35_GUIDE']).items():
        path=card_path(locale).parent.parent/'record-picker/guides/index.html'
        s=path.read_text()
        anchor='<div id="rp-guide"'
        require(s.count(anchor)==1,'Guide '+locale)
        lines=[html.escape(x) for x in parts]
        heading='<h2><bdi dir="ltr">Record Picker 3.5 · '+platforms+'</bdi></h2>'
        notice='<div id="rp-35" data-live-rp35>'+heading
        for key,text in zip(['21','22','23 24'],lines[:3]):
            notice+='<p data-rp-use="'+key+'">'+text+'</p>'
        notice+='</div>'
        s=re.sub(r'<div id="rp-35" data-live-rp35>.*?</div>', '',s,flags=re.S)
        s=record_35_access(s.replace(anchor,notice+anchor), locale)
        if full:
            plans='<p data-rp-plans><strong>Free</strong> · '+lines[3]+'<br><strong>Pro</strong> · '+lines[4]+'</p>'
            s,n=re.subn(r'<p data-rp-plans>.*?</p>',lambda _:plans,s,flags=re.S)
            require(n==1,'Plans '+locale)
        write(path,s)

def record(platforms):
    full=platforms=='iPhone · iPad · Mac'
    # Keep historical screenshots, their captions, and the Windows release unchanged.
    language_paths={'fr':'fr-FR','nb':'no','ar':'ar-SA','de':'de-DE','nl':'nl-NL'}
    language_paths.update({k.lower():k for k in COPY})
    for p in ROOT.rglob('index.html'):
        if '.git' in p.parts:continue
        s=p.read_text()
        if 'rp35announce' in s:
            fr='lang="fr' in s[:350]
            label=('Disponible' if fr else 'Available')+' · Record Picker 3.5'
            s=re.sub(r'(<a class="rp35announce" href="#rp35">).*?</a>',lambda m:m[1]+label+' <span>· '+platforms+' ↓</span></a>',s)
            s=re.sub(r'<p class="rp35tag">.*?</p>','<p class="rp35tag">'+label+'</p>',s)
            s=re.sub(r'<p class="rp35date">.*?</p>','<p class="rp35date">'+platforms+'</p>',s)
        if full and '3.3' in s:
            locale=language_paths.get(p.relative_to(ROOT).parts[0], 'en-US')
            note=html.escape(COPY[locale])
            s=re.sub(r'<p class="release-32-summary">[^<]*3\.3[^<]*</p>', lambda m:'<p class="release-32-summary">Record Picker 3.5 · '+note+'</p>',s)
            s=s.replace('"softwareVersion":"3.3"','"softwareVersion":"3.5"').replace('data-release-version="3.3"','data-release-version="3.5"')
            s=re.sub(r'<(?:span id="site-footer-version"|span class="v"|p class="(?:kicker|release-platform-summary)"|h2 id="release33-title")>[^<]*</(?:span|p|h2)>',lambda m:m[0].replace('3.3','3.5'),s)
        write(p,s)
    record_guides(platforms)
    if not full:return
    path=ROOT/'data/release-state.json'
    state=json.loads(path.read_text())
    for name in ('current_release','next_release'):
        section=state[name]
        require(section['version'] in ('3.3','3.5'),'Unexpected RP release state')
        section['version']='3.5'
        for key in ['iphone','ipad','watch','mac']:section['platform_versions'][key]='3.5'
    if '3.3' not in state['historical_releases']:state['historical_releases'].insert(0,'3.3')
    v=state['verified_public_versions']
    v['checked_at']=datetime.date.today().isoformat()
    v['record_picker'].update(ios='3.5',mac='3.5')
    for oskey in ('ios','mac'):v[oskey+'_note']='Apple France public product page confirmed 3.5.'
    dump(path,state)

def platform_names(live):
    return ' · '.join(v for v,k in [('iPhone','iPhone'),('iPad','iPhone'),('Mac','Mac')] if k in live)

def apply(app, live, imports=()):
    platforms=platform_names(live)
    require(platforms,'Empty release')
    update_cards(app,platforms)
    if app=='meal-picker':
        require(set(imports or ())<=set(live),'Import without release')
        meal(platforms, None if imports is None else platform_names(imports))
    else:
        {'record-picker':record,'book-picker':book}[app](platforms)

def rollout_meal(before,after,results):
    app='meal-picker'
    prior=before.get(app,[])
    previous=before.get(MEAL_IMPORT,[])
    public={p:v for p,v in results.items() if v in ('1.2','1.2.0')}
    live=new_platforms(app,prior,public)
    imports=previous
    try:
        meal_notes()
        print('Meal Picker 1.2 notes verified for 50 locales')
    except (KeyError,ValueError,TypeError):
        print('::warning::Meal Picker import notes unavailable')
        if live!=prior:
            apply(app,live,None)
            after[app]=live
        return
    else:
        reviewed=verified_release(app,public,os.environ.get('MEAL12_DEV'))
        imports=new_platforms(app,previous,reviewed)
    if live!=prior or imports!=previous:
        apply(app,live,imports)
        after[app]=live
        if imports:
            after[MEAL_IMPORT]=imports

def new_platforms(app, previous, results):
    # A missing response cannot revoke an already published platform.
    confirmed=set(previous)
    for platform,value in results.items():
        if value and re.fullmatch(re.escape(APPS[app][2])+r'(?:\.\d+)?',value):
            confirmed.add(platform)
    return [p for p in PLATFORMS if p in confirmed]

def verified_release(app, results, raw):
    """Use only the release attested by DEV. Apple groups iPad with iPhone."""
    target=APPS[app][2]
    count=24 if app=='meal-picker' else 20
    try:
        data=json.loads(raw)
        require(isinstance(data,dict) and data.get('app')==app and data.get('schema')==1,'Wrong approval')
        devices=data.get('devices')
        require(isinstance(devices,dict),'Missing devices')
    except (TypeError,ValueError):
        print('::warning::',app,target,'DEV file unavailable')
        return {}
    accepted={}
    for platform,group in [('iPhone',('iPhone','iPad')),('Mac',('Mac',))]:
        builds=set()
        for device in group:
            d=devices.get(device)
            if not isinstance(d,dict) or d.get('version')!=target or d.get('reviewed')!=list(range(1,count+1)):
                break
            if not isinstance(d.get('build'),str) or not re.fullmatch(r'[0-9]+(?:[.][0-9]+)*',d['build']):
                break
            if app=='meal-picker' and d['build']!='335':
                break
            builds.add(d['build'])
        else:
            if len(builds)==1:
                print(app,platform,'DEV ready',count)
                if results.get(platform) in (target,target+'.0'):
                    accepted[platform]=results[platform]
                continue
        print(app,platform,'DEV pending')
        if results.get(platform) in (target,target+'.0'):
            print('::warning::',app,platform,'Apple live, waiting for DEV review of',
                  'import instructions' if app=='meal-picker' else 'release notes')
    return accepted

def refresh_dates():
    paths=subprocess.check_output(['git','diff','--name-only','HEAD'],text=True,cwd=ROOT).splitlines()
    urls={'https://recordpicker.app/'+f.removesuffix('index.html') for f in paths if f.endswith('.html')}
    today=datetime.date.today().isoformat()
    for name in ['sitemap.xml','sitemap-media.xml','sitemap-book-picker.xml','sitemap-meal-picker.xml']:
        p=ROOT/name
        text=re.sub(r'(<loc>([^<]+)</loc>)(?:\s*<lastmod>[^<]+</lastmod>)?',
                    lambda m:m[1]+'<lastmod>'+today+'</lastmod>' if m[2] in urls and name!='sitemap-meal-picker.xml' else m[0],p.read_text())
        write(p,text)

def emit(key,value):
    print(key,value)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a') as f:print(key+'='+value,file=f)

def main():
    before=json.loads(STATE.read_text()) if STATE.exists() else {}
    after=dict(before)
    record_ready=True
    if before.get('record-picker')!=list(PLATFORMS):
        try:
            record_copy(os.environ['RP35_GUIDE'])
            print("Record Picker notes verified for 50 locales")
        except (KeyError,ValueError,TypeError,OSError,EOFError):
            record_ready=False
            print("::warning::Record Picker notes missing or invalid. Only Record Picker is paused.")
    ready=True
    if before.get('book-picker')!=list(PLATFORMS):
        try:
            book_notes(os.environ['BOOK_PICKER_11_COPY'])
            print("Book Picker notes verified for 50 locales")
        except (KeyError,ValueError,TypeError):
            ready=False
            print("::warning::Book Picker notes missing or invalid. Only Book Picker is paused.")
    pack36=None
    try:
        pack36=record_36.unpack(os.environ['RP36_GUIDES'],COPY)
        count=sum(len(x) for x in pack36['approved'].values())
        print('Record Picker 3.6: 50 locales verified, DEV approvals',count,'/18')
    except (KeyError,ValueError,TypeError,OSError,EOFError):
        print('::warning::Invalid Record Picker 3.6 package. Only 3.6 notes are paused.')
    pending=[(app,p) for app in APPS for p in PLATFORMS if p not in before.get(app,[]) or
             (app=='meal-picker' and p not in before.get(MEAL_IMPORT,[])) or
             (app=='record-picker' and pack36 is not None)]
    responses={app:{} for app in APPS}
    errors=[]
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        jobs={(app,p):pool.submit(fetch,app,p) for app,p in pending}
        for (app,p),job in jobs.items():
            try:
                responses[app][p]=job.result()
                print(app,p,responses[app][p] or 'initial listing without update history',url(app,p))
            except Exception as e:
                errors.append((app,p))
                print('::warning::',app,p,type(e).__name__,str(e)[:120])
    for app in APPS:
        if app=='record-picker' and not record_ready:
            continue
        if app=='book-picker' and not ready:
            continue
        if app=='meal-picker':
            rollout_meal(before,after,responses[app])
            continue
        previous=before.get(app,[])
        results=responses[app]
        if app=='book-picker':
            results=verified_release(app,results,os.environ.get('BOOK11_DEV'))
        live=new_platforms(app,previous,results)
        if live!=previous:
            apply(app,live)
            after[app]=live
    if pack36 is not None:
        previous=before.get(record_36.KEY,{})
        live=record_36.confirmed(pack36,previous,responses['record-picker'])
        if live!=previous:
            paths={l:card_path(l).parent.parent/'record-picker/guides/index.html' for l in COPY}
            for path,content in record_36.prepare(pack36,live,paths).items():
                write(path,content)
            after[record_36.KEY]=live
        if any(record_36.VERSION.fullmatch(v or '') for v in responses['record-picker'].values()) and not live:
            print('::warning::3.6 is public but no matching DEV approval is available.')
    changed=after!=before
    if changed:
        refresh_dates()
        dump(STATE,after)
    # A later scheduled run can recover a cancelled deployment, even after a successful push.
    publish=changed
    if not changed and after:
        try:
            with urlopen('https://recordpicker.app/data/apple-rollout.json',timeout=25) as r:
                public=json.load(r)
            publish=public!=after
        except Exception as e:
            if getattr(e,'code',None)==404:publish=True
            else:raise
    emit('changed',str(changed).lower())
    emit('publish',str(publish).lower())
    if pending and len(errors)==len(pending):
        raise SystemExit('All remaining Apple checks failed. No unverified release was announced.')

if __name__=='__main__':main()
