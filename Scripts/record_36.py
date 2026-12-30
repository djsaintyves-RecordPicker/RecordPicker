"""Render only DEV-cleared usage notes on matching public Apple platforms."""
import base64, gzip, html, json, re

KEY = 'record-picker-3.6'
IDS = tuple(str(i) for i in range(25,31))
DEVICES = {'iPhone':'iPhone', 'iPad':'iPhone', 'Mac':'Mac'}
TIERS = ('Free', 'Pro', 'Free + Pro', 'Light + Pro')
VERSION = re.compile(r'3\.6(?:\.\d+)?')

def unpack(raw, locales):
    pack = json.loads(gzip.decompress(base64.b64decode(raw.strip(), validate=True)))
    if not isinstance(pack,dict) or pack.get('version')!='3.6' or pack.get('app')!='6780422305':
        raise ValueError('Invalid app or version')
    notes, approvals = pack['notes'],pack['approved']
    if not isinstance(notes,dict) or len(notes)!=50 or set(notes)!=set(locales):
        raise ValueError('Incomplete locales')
    for lines in notes.values():
        if not isinstance(lines,list) or len(lines)!=6 or not all(isinstance(s,str) and len(s.strip())>12 and '<' not in s for s in lines) or len(set(lines))!=6:
            raise ValueError('Invalid usage copy')
    if not isinstance(approvals,dict) or set(approvals)-set(IDS):
        raise ValueError('Invalid usage IDs')
    for devices in approvals.values():
        if not isinstance(devices,dict) or set(devices)-set(DEVICES):
            raise ValueError('Invalid devices')
        for decision in devices.values():
            if not isinstance(decision,dict) or decision.get('tier') not in TIERS or not VERSION.fullmatch(decision['version']) or not re.fullmatch('[1-9][0-9]*',decision['build']):
                raise ValueError('Invalid release decision')
    return pack

def confirmed(pack, previous, public):
    # A missing response cannot clear a previously verified platform.
    result={k:dict(v) for k,v in previous.items()}
    for key, devices in pack['approved'].items():
        for device, decision in devices.items():
            if public.get(DEVICES[device])==decision['version']:
                result.setdefault(key,{})[device]=decision['tier']
    return result

def render(raw, lines, live):
    anchor='<div id="rp-35"'
    if anchor not in raw:
        anchor='<div id="rp-guide"'
    if raw.count(anchor)!=1:
        raise ValueError('Guide anchor missing')
    rows=[]
    for i,key in enumerate(IDS):
        if key not in live:
            continue
        labels=[]
        for tier in TIERS:
            devices=[p for p in DEVICES if live[key].get(p)==tier]
            if devices:
                labels.append(' / '.join(devices)+' · '+tier)
        if not labels:
            raise ValueError('Missing platform')
        rows.append('<p data-rp36-use="'+key+'"><strong><bdi dir="ltr">'+' · '.join(labels)+'</bdi></strong><br>'+html.escape(lines[i])+'</p>')
    block='<div id="rp-36"><h2><bdi dir="ltr">Record Picker 3.6</bdi></h2>'+''.join(rows)+'</div>'
    raw=re.sub(r'<div id="rp-36">.*?</div>', '',raw,flags=re.S)
    return raw.replace(anchor,block+anchor)

def prepare(pack, live, paths):
    # Prepare the entire batch before touching any page.
    return {path:render(path.read_text(),pack['notes'][locale],live) for locale,path in paths.items()}
