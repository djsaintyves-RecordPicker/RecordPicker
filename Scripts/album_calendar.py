"""Generate bilingual static pages and rolling RSS 2.0 from reviewed album dates."""
import argparse
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from email.utils import format_datetime
from html import escape as esc
from pathlib import Path
from urllib.parse import urlparse
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://recordpicker.app'
PARIS = ZoneInfo('Europe/Paris')
ART = SITE + '/assets/social/social-home.png'
MONTHS = ['January February March April May June July August September October November December'.split(),
          'janvier février mars avril mai juin juillet août septembre octobre novembre décembre'.split()]
PATHS = ['/album-anniversaries/', '/fr/anniversaires-albums/']
ATOM = 'http://www.w3.org/2005/Atom'
ET.register_namespace('atom', ATOM)


def load():
    items = defaultdict(list)
    ids = set()
    for release, artist, title, qid, link in json.loads((ROOT/'data/album-anniversaries.json').read_text()):
        day = date.fromisoformat(release)
        if not (artist and title and re.fullmatch(r'Q[0-9]+', qid) and qid not in ids
                and urlparse(link).scheme == 'https' and urlparse(link).hostname in
                {'fr.wikipedia.org', 'en.wikipedia.org', 'www.thewho.com', 'www.udiscovermusic.com', 'musicbrainz.org'}):
            raise ValueError((qid, title))
        ids.add(qid)
        items[day.month, day.day].append((day, artist, title, qid, link))
    return dict(sorted(items.items()))


def render(items, now, fr):
    tr = lambda en, french: french if fr else en
    months = MONTHS[fr]
    lang = tr('en', 'fr')
    base = PATHS[fr]
    feed = SITE + base + 'feed.xml'
    name = tr('Album anniversaries', 'Anniversaires d’albums')
    home = tr('/', '/fr/')
    choose = home + 'record-picker/guides/choose/'
    def label(m, d):
        return (('1er' if d == 1 else str(d))+' '+months[m-1]) if fr else f'{months[m-1]} {d}'
    def url(m, key=''):
        return base + f'{m:02}/' + ('#'+key if key else '')
    def age(n):
        return str(n)+tr(' year' if n == 1 else ' years', ' an' if n == 1 else ' ans')
    def day_items(dt):
        return [r for r in items.get((dt.month, dt.day), []) if r[0].year < dt.year]
    def markup(rows, year=None):
        out = []
        for dt, artist, album, key, src in rows:
            extra = f'<b>{age(year-dt.year)}</b>' if year else ''
            provider = {'fr.wikipedia.org':'Wikipédia (FR)', 'en.wikipedia.org':'Wikipedia', 'www.thewho.com':'The Who', 'musicbrainz.org':'MusicBrainz','www.udiscovermusic.com':'uDiscover Music'}[urlparse(src).hostname]
            out.append(f'''<li id="{key}"><div><strong>{esc(album)}</strong><span>{esc(artist)}</span></div>
<div class="ca-date"><time datetime="{dt}">{dt.year}</time>{extra}</div>
<div class="ca-sources"><a href="https://www.wikidata.org/wiki/{key}">Wikidata</a> · <a href="{esc(src)}">{provider}</a></div></li>''')
        return '<ul class="ca-tracks">'+''.join(out)+'</ul>'
    index = json.loads((ROOT/'data/nme-2013.json').read_text())
    known = {r[3]: r for rows in items.values() for r in rows}
    index_name = tr('NME’s 500 albums', 'Les 500 albums du NME')
    index_path = base+'nme-2013/'
    def page(m):
        special = m == 'nme'
        if special:
            m = None
        suffix = f'{m:02}/' if m else ''
        if special: suffix = 'nme-2013/'
        canonical = SITE + base + suffix
        month = months[m-1] if m else ''
        title = (tr(f'{month} album anniversaries', f'Anniversaires d’albums en {month}') if m else name)+' | Record Picker'
        desc = (tr(f'Explore albums released in {month}, with original dates, artists and source links. Pick a record to revisit with Record Picker.',
                   f'Retrouvez les albums sortis en {month}, classés par jour, avec les artistes, les dates de sortie et les sources. Un disque à réécouter avec Record Picker.') if m else
                tr('What album came out on this day? Browse release anniversaries by month, check the sources and follow the Record Picker RSS feed.',
                   'Quel album est sorti un jour comme aujourd’hui ? Parcourez les anniversaires par mois, consultez les sources et abonnez-vous au flux RSS de Record Picker.'))
        nav = ''.join(f'<a href="{url(i)}"'+(' aria-current="page"' if m==i else '')+f'>{months[i-1].capitalize()}</a>' for i in range(1,13))
        nexts = []
        for offset in range(370):
            dt = now + timedelta(days=offset)
            if day_items(dt):
                nexts.append(dt)
                if len(nexts)==5: break
        featured = nexts[0]
        if special:
            heading = index_name
            title = heading+' · 2013 | Record Picker'
            intro = f'<a href="{base}">← {name}</a> · 2013'
            desc = tr('Explore all 500 albums from NME’s October 2013 selection by artist, with release dates, sources and links to the anniversary calendar.',
                      'Retrouvez les 500 albums choisis par le NME en octobre 2013, par artiste, avec leurs dates de sortie, les sources et les liens vers le calendrier.')
            count = sum(k in known for _,_,_,k,_ in index)
            contents = '<p>'+tr(f'In its 26 October 2013 issue, NME picked 500 albums. Browse them here by artist. The {count} linked dates open the calendar. Short dates indicate that the exact day still needs checking.',
                                f'Dans son numéro du 26 octobre 2013, le NME a sélectionné 500 albums. Les voici par artiste. Les {count} dates cliquables ouvrent le calendrier. Quand le jour reste à vérifier, nous indiquons le mois ou l’année si possible.')+'</p>'
            rows = []
            listing = []
            for stamp, artist, album, key, src in index:
                if key in known:
                    dt, _, _, _, src = known[key]
                    shown = label(dt.month,dt.day)+(' ' if fr else ', ')+str(dt.year)
                    shown = f'<a href="{url(dt.month,key)}">{shown}</a>'
                else:
                    dt = None
                    shown = stamp or tr('Unconfirmed','À confirmer')
                    if len(stamp)==7:
                        shown = months[int(stamp[-2:])-1]+' '+stamp[:4]
                listing.append((dt,artist,album,key,src))
                rows.append(f'''<li id="{key}"><div><strong>{esc(album)}</strong><span>{esc(artist)}</span></div>
<div class="ca-date">{shown}</div><div class="ca-sources"><a href="https://www.wikidata.org/wiki/{key}">Wikidata</a> · <a href="{esc(src)}">{tr('Source','Source')}</a></div></li>''')
            contents += '<ul class="ca-tracks">'+''.join(rows)+'</ul>'
        elif m:
            dates = [(a,d,rows) for (a,d),rows in items.items() if a==m]
            heading = month.capitalize()
            intro = f'<a href="{base}">← {name}</a>'
            contents = '<div class="ca-jump">'+''.join(f'<a href="#d{d}">{d}</a>' for _,d,_ in dates)+'</div>'
            contents += ''.join(f'<section class="ca-day" id="d{d}"><h2><a href="#d{d}">{label(a,d)}</a></h2>{markup(rows)}</section>' for a,d,rows in dates)
            prev, nxt = (m-2)%12+1, m%12+1
            contents += f'<div class="ca-step"><a href="{url(prev)}">← {months[prev-1].capitalize()}</a><a href="{url(nxt)}">{months[nxt-1].capitalize()} →</a></div>'
            contents = f'<div id="catalog">{contents}</div>'
            listing = [r for _,_,rows in dates for r in rows]
        else:
            heading = name
            intro = tr('Which record will you revisit today?', 'Quel disque allez-vous réécouter aujourd’hui ?')
            listing = day_items(featured)
            tag = tr('Today','Aujourd’hui') if featured == now else tr('Next anniversary','Prochain anniversaire')
            contents = f'<section class="ca-feature"><p>{tag} · {featured.year}</p><h2><a href="{url(featured.month,"d"+str(featured.day))}">{label(featured.month,featured.day)}</a></h2>{markup(listing,featured.year)}</section>'
            contents += '<h2>'+tr('Coming up','Les prochains jours')+'</h2><div class="ca-next">'
            for dt in nexts[1:]:
                _,artist,record,key,_ = day_items(dt)[0]
                contents += f'<a href="{url(dt.month,key)}"><b>{label(dt.month,dt.day)}</b><strong>{esc(record)}</strong>{esc(artist)}</a>'
            contents += '</div>'
            contents = f'<!-- daily {now} -->'+contents+'<!-- end daily -->'
        albums = [{'@type':'ListItem','position':i,'item':{'@type':'MusicAlbum','name':album,
                   'byArtist':{'@type':'MusicGroup','name':artist},**({'datePublished':dt.isoformat()} if dt else {}),
                   'url':canonical+'#'+key if special else SITE+url(dt.month,key),'sameAs':'https://www.wikidata.org/wiki/'+key,'citation':src}}
                  for i,(dt,artist,album,key,src) in enumerate(listing,1)]
        schema = {'@context':'https://schema.org','@type':'CollectionPage','name':title,'url':canonical,
                  'inLanguage':lang,'publisher':{'@type':'Organization','name':'Record Picker','url':SITE+'/'},
                  'mainEntity':{'@type':'ItemList','itemListElement':albums}}
        schema_text = json.dumps(schema,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
        links = ''.join(f'<link rel="alternate" hreflang="{code}" href="{SITE+path+suffix}">' for code,path in zip(['en','fr','x-default'],PATHS+[PATHS[0]]))
        method = tr('We publish anniversaries when the release day, month and year on Wikidata match the linked source. Sources can share data. Dates may vary by country and edition. This selection is independent of your library.',
                    'Nous publions les anniversaires dont le jour, le mois et l’année de sortie concordent entre Wikidata et la source indiquée. Ces sources peuvent partager des données. Les dates varient parfois selon les pays et les éditions. Cette sélection est indépendante de votre collection.')
        search = tr('Search by artist, album or year', 'Rechercher par artiste, album ou année')
        return f'''<!doctype html>
<html lang="{tr('en','fr-FR')}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}"><link rel="canonical" href="{canonical}">{links}
<link rel="alternate" type="application/rss+xml" title="{name} · Record Picker" href="{feed}">
<meta property="og:url" content="{canonical}"><meta property="og:type" content="website"><meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:image" content="{ART}"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/assets/brand/icon-512.png"><link rel="stylesheet" href="/assets/css/rp2026.css?v=20261120"><link rel="stylesheet" href="/assets/css/album-calendar.css">
<script type="application/ld+json">{schema_text}</script>
<script defer src="/assets/js/album-calendar.js"></script><script defer src="/apps/campaign-links.js?v=20261018"></script></head>
<body class="rp26 calendar"><a class="skip" href="#main">{tr('Skip to content','Aller au contenu')}</a>
<header><div class="ca-bar"><a href="{home}"><img width="34" height="34" src="/assets/brand/icon-512.png" alt="">Record Picker</a>
<a hreflang="{tr('fr','en')}" href="{PATHS[not fr]+suffix}">{tr('Français','English')}</a><a class="ca-rss" href="{feed}">{tr('RSS feed','Flux RSS')} ↗</a></div></header>
<main id="main"><div class="ca-title"><div><p>{intro}</p><h1>{heading}</h1></div><div class="ca-disc" aria-hidden="true"></div></div>
<nav aria-label="{tr('Months','Mois')}">{nav}</nav>
<div role="search" id="album-search" data-base="{base}" hidden><input type="search" aria-label="{search}" placeholder="{search}"><div role="status"></div><ul></ul></div>
{f'<p><a href="{index_path}">{index_name} · 2013 →</a></p>' if not special else ''}
{contents}
<aside><h2>{tr('From the calendar to your shelf','Du calendrier à votre platine')}</h2>
<p>{tr('Own one of these albums? Find your copy in Record Picker or try Today’s Pick to explore a connection between your records and music news.', 'Vous possédez un de ces albums ? Retrouvez votre exemplaire dans Record Picker ou essayez Disque du jour pour découvrir un lien entre votre collection et l’actualité musicale.')}</p>
<a href="{choose}">{tr('Choose a record','Choisir un disque')}</a> · <a href="{home}record-picker/guides/import-discogs/">{tr('Import from Discogs','Importer depuis Discogs')}</a></aside>
<footer><h2>{tr('About the dates','À propos des dates')}</h2><p>{method}</p>
<p>{tr('Copy the link into your RSS reader for the last 14 days of anniversaries. Dates follow Paris time.', 'Copiez le lien dans votre lecteur RSS pour suivre les anniversaires des 14 derniers jours, à l’heure de Paris.')}</p>
<a href="{feed}">{feed}</a><p><a href="/press/">{tr('Press','Presse')}</a> · <a href="https://www.instagram.com/recordpicker/">Instagram</a></p></footer></main></body></html>
'''
    for m in range(13):
        yield (url(m) if m else base)+'index.html', page(m)
    yield index_path+'index.html', page('nme')
    rss = ET.Element('rss',version='2.0')
    channel = ET.SubElement(rss,'channel')
    def add(parent,key,val):
        ET.SubElement(parent,key).text=val
    add(channel,'title',name+' · Record Picker')
    add(channel,'link',SITE+base)
    add(channel,'language',lang)
    add(channel,'description',tr('Albums released on this day in music history.', 'Les albums sortis à cette date dans l’histoire de la musique.'))
    ET.SubElement(channel,'{'+ATOM+'}link',href=feed,rel='self',type='application/rss+xml')
    for offset in range(14):
        dt = now - timedelta(days=offset)
        for issued,artist,title,key,src in day_items(dt):
            item=ET.SubElement(channel,'item')
            link=SITE+url(dt.month,key)
            add(item,'title',f'{artist} — {title} · {age(dt.year-issued.year)}')
            add(item,'link',link)
            ET.SubElement(item,'guid',isPermaLink='false').text=f'{link}/{dt.year}'
            add(item,'pubDate',format_datetime(datetime.combine(dt,datetime.min.time(),PARIS)))
            text=tr(f'{artist} released {title} on {label(dt.month,dt.day)}, {issued.year}.',
                    f'Le {label(dt.month,dt.day)} {issued.year} sortait {title} de {artist}.')
            add(item,'description',esc(text)+' <a href="'+esc(src)+'">Source</a> · <a href="'+link+'">Record Picker</a>')
    ET.indent(rss)
    yield base+'feed.xml',ET.tostring(rss,encoding='utf-8',xml_declaration=True).decode()+'\n'


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--date',type=date.fromisoformat,default=datetime.now(PARIS).date())
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    items=load()
    for lang in (0,1):
        for path,body in render(items,args.date,lang):
            dest=ROOT/path.lstrip('/')
            if args.check:
                if dest.read_text()!=body: raise SystemExit('Out of date: '+path)
            else:
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_text(body)
    print(sum(map(len,items.values())), 'albums,',len(items),'dates',args.date)
