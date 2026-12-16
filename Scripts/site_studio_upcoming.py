"""Add the announced projects and proposed suite offer without implying App Store availability."""
import json,re
from pathlib import Path
from html import escape
ROOT=Path(__file__).resolve().parents[1]

def downloads(source):
    if 'data-moop-download' in source:
        return source
    links = '<a data-moop-download="ios" href="https://apps.apple.com/app/id6826992764" data-umami-event="store_click" data-umami-event-destination="apple_ios">Moovie Picker · iPhone · iPad</a><a data-moop-download="mac" href="https://apps.apple.com/app/id6826992764?platform=mac" data-umami-event="store_click" data-umami-event-destination="apple_mac">Moovie Picker · Mac</a>'
    return re.sub(r'(<a\b[^>]*data-book-download[^>]*>.*?</a>)', lambda match: match[0] + links, source, count=1, flags=re.S)

def normalize(source):
    source = downloads(source)
    if '/apps/styles.css' not in source or 'id="meal-picker"' not in source:
        return source
    data=json.loads((ROOT/'data/studio-upcoming-apps-2026-10-26.json').read_text())
    match=re.search(r'<html[^>]*lang="([^"]+)"',source)
    language=(match[1] if match else 'en').split('-')[0]
    if match and match[1].startswith('zh-'):
        language='zh-CN' if match[1]=='zh-Hans' else 'zh-TW'
    if language=='nb':language='no'
    c=data['copy'].get(language,data['copy']['en'])
    for ident in ('moovie-picker','book-picker','bundle-rps'):
        source=re.sub(r'<article\b[^>]*id="'+ident+r'".*?</article>','',source,flags=re.S)
    cards=[]
    for ident,name,tag,title,body in [('moovie-picker','Moovie Picker','movies','movieTitle','movieBody'),('book-picker','Book Picker','books','bookTitle','bookBody')]:
        cards.append('<article class="card project-card" id="'+ident+'"><div class="project-card-head"><p class="tag">'+escape(c[tag])+'</p><img class="app-icon" src="/apps/assets/'+ident+'-icon.png?v=20261026-native" alt="" width="64" height="64" loading="lazy"><h2>'+name+'</h2></div><div class="project-card-body"><p><strong>'+escape(c[title])+'</strong></p><p>'+escape(c[body])+'</p><p class="availability">'+escape(c.get('movieStatus',c['status']) if ident=='moovie-picker' else c['status'])+'</p></div><div class="project-card-actions">'+ ('<div class="project-store-grid"><a class="store-button store-appstore" href="https://apps.apple.com/app/id6826992764?pt=129016722&amp;ct=Moovie_Studio&amp;mt=8" data-umami-event="store_click" data-umami-event-destination="apple_ios"><img src="/apps/assets/appstore.svg" alt="" width="26" height="26" class="store-logo"><span class="store-label"><strong>App Store</strong><small>iPhone · iPad</small></span></a><a class="store-button store-appstore" href="https://apps.apple.com/app/id6826992764?platform=mac&amp;pt=129016722&amp;ct=Moovie_Studio&amp;mt=8" data-umami-event="store_click" data-umami-event-destination="apple_mac"><img src="/apps/assets/appstore.svg" alt="" width="26" height="26" class="store-logo"><span class="store-label"><strong>App Store</strong><small>Mac</small></span></a></div><a href="/moop/'+('fr' if language=='fr' else 'en')+'/">Moovie Picker →</a>' if ident=='moovie-picker' else '') +'</div></article>')
    source=re.sub(r'(?=<article\b[^>]*id="dulpi")',lambda _:''.join(cards),source,count=1)
    source=re.sub(r'(<article\b[^>]*id="dulpi".*?<p class="tag">)\d{2}',r'\g<1>08',source,count=1,flags=re.S)
    bundle = '<article class="card project-card" id="bundle-rps"><div class="project-card-head"><p class="tag">'+escape(c['bundleTag'])+'</p><img class="app-icon" src="/assets/brand/icon-192.png" alt="" width="64" height="64" loading="lazy"><h2>Suite Record Picker</h2></div><div class="project-card-body"><p><strong>'+escape(c['bundleTitle'])+'</strong></p><p>'+escape(c['bundleBody'])+'</p><p class="availability">'+escape(c['bundleStatus'])+'</p></div><div class="project-card-actions"></div></article>'
    source=re.sub(r'(<article\b[^>]*id="dulpi".*?</article>)',lambda match:bundle+match[0],source,count=1,flags=re.S)
    # Keep app discovery first; the monthly playlists follow the project grid.
    playlist = re.search(r'<section\b[^>]*id="playlists".*?</section>',source,re.S)
    if playlist:
        block=playlist[0]
        source=source[:playlist.start()]+source[playlist.end():]
        source=re.sub(r'(?=<section\b[^>]*id="community")',lambda _:block,source,count=1)
    # Keep the verified Book Picker iOS release when regenerating Studio cards.
    def book_release(match):
        card = re.sub(r'<p class="availability">.*?</p>', '<p class="availability">iPhone · iPad — App Store</p>', match[0], flags=re.S)
        actions = '<div class="project-store-grid"><a class="store-button store-appstore" href="https://apps.apple.com/app/id6826948524" data-umami-event="store_click" data-umami-event-destination="apple_ios">App Store · iPhone · iPad</a></div><a href="/book-picker/' + ('fr' if language == 'fr' else 'en') + '/">Book Picker →</a>'
        return card.replace('<div class="project-card-actions"></div>', '<div class="project-card-actions">' + actions + '</div>')
    source = re.sub(r'<article\b[^>]*id="book-picker".*?</article>', book_release, source, flags=re.S)
    from book_picker_public_pages import studio
    from harmonize_studio_cards import update as unify_cards
    return unify_cards(studio(source))

if __name__=='__main__':
    count=0
    for path in ROOT.glob('**/apps/index.html'):
        source=path.read_text();updated=normalize(source)
        if updated!=source:path.write_text(updated);count+=1
    print('Studio upcoming app cards updated:',count)
