#!/usr/bin/env python3
"""Nearest-city matching for shark-attack locations in OpenRefine (US, Australia, South Africa).

For every row whose Country is Usa, Australia or South Africa this pipeline
  1. geocodes the free-text Location (with State) using OpenStreetMap Nominatim,
  2. finds the nearest city or town by great-circle (Haversine) distance using GeoNames,
  3. attaches that city's Wikidata QID (via the GeoNames ID, P1566),
  4. writes the results back into the OpenRefine project as new columns, and
  5. marks the QID column as reconciled (matched) to Wikidata.
The original State and Location values are never modified, and locations themselves are never
reconciled to Wikidata -- only the nearest city is.

Run the steps in order, from one working directory (use --dir to choose it). Standard library only.

  export        PROJECT=<id> python3 shark_city_matching.py export          -> allrows.json
  prep                       python3 shark_city_matching.py prep            -> unique.json
  geocode                    python3 shark_city_matching.py geocode         -> geo.jsonl (1 request/second, resumable)
  places --tier 1            python3 shark_city_matching.py places --geonames DIR --tier 1   -> places.tsv
  qids                       python3 shark_city_matching.py qids --subdir .                  -> places_qid.tsv
  retry                      python3 shark_city_matching.py retry           -> retry.jsonl (needs review/out_*.json, see below)
  nearest                    python3 shark_city_matching.py nearest         -> final.json, nearest.json
  places --tier 2 / qids --subdir tier2 --no-name-search   (small towns for remote sites and territories; run
                                                             after a first `nearest`, then run `nearest` again)
  build-ops                  python3 shark_city_matching.py build-ops       -> ops.json
  apply         PROJECT=<id> python3 shark_city_matching.py apply           (undo from OpenRefine's Undo/Redo tab)
  -- reconcile the "Nearest City Wikidata QID" column against Wikidata in OpenRefine, then --
  match-qids    PROJECT=<id> python3 shark_city_matching.py match-qids

Inputs
  GeoNames dumps (US, AU, ZA, and for territories GU, PR, VI, AS, UM, CC, NF .txt) from
  https://download.geonames.org/export/dump/ . Environment: PROJECT (OpenRefine project id), HOST
  (default http://127.0.0.1:3333), UA (a User-Agent identifying you; Nominatim's usage policy requires one).

Manual / agent-assisted steps (done once, not scripted)
  * Failed geocodes: parallel review agents were given chunks of the failures (id, country, state, location)
    and asked, without any network calls, for up to 3 better OSM-friendly query strings, a corrected state
    name and a confidence. Their output, review/out_<n>.json = [{id, canon_state, queries, confidence}],
    is what `retry` consumes.
  * QID spot-check: name-search QIDs were checked against Wikidata labels and instance-of values; suspect
    ones were written to qid_check.json ([{geonameid, verdict: "ok"|"suspect"}]) and are dropped by `nearest`.

Design notes
  * "City" = a place with 5,000+ people or a regional seat (tier 1). If no tier-1 city is within 25 miles,
    towns of 500+ with a QID (tier 2) are used and flagged. GeoNames has no weather-station data, so swap
    in a station list if you need that guarantee.
  * City Match Flag values: ok, qid_fallback, no_qid, remote, remote_small_town.
  * Data sources: OpenStreetMap (ODbL), GeoNames (CC BY), Wikidata (CC0). Credit them when publishing.
"""
import argparse, collections, csv, glob, json, math, os, re, sys, time
import urllib.error, urllib.parse, urllib.request

HOST = os.environ.get('HOST', 'http://127.0.0.1:3333')
UA = os.environ.get('UA', 'shark-city-matching/1.0 (set the UA env var to your own contact)')
TARGETS = {'Usa': 'us', 'Australia': 'au', 'South Africa': 'za'}
QID_COL, CITY_COL = 'Nearest City Wikidata QID', 'Nearest City'
ADMIN_SEATS = ('PPLA', 'PPLA2', 'PPLC', 'PPLG')
csv.field_size_limit(10**9)


# ---------------------------------------------------------------- shared helpers
def project():
    if not os.environ.get('PROJECT'):
        sys.exit('set PROJECT=<OpenRefine project id>')
    return os.environ['PROJECT']


def refine(path, data=None, csrf=False, timeout=900):
    url = HOST + path
    if csrf:
        tok = json.load(urllib.request.urlopen(HOST + '/command/core/get-csrf-token'))['token']
        url += ('&' if '?' in url else '?') + 'csrf_token=' + tok
    body = urllib.parse.urlencode(data).encode() if data else None
    return json.load(urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=timeout))


def cell(row, i):
    c = row['cells'][i] if i < len(row['cells']) else None
    return str((c or {}).get('v') or '').strip() if c else ''


def hav(lat1, lon1, lat2, lon2):
    """Great-circle distance in miles."""
    a, b, c, d = map(math.radians, (lat1, lon1, lat2, lon2))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 2 * 3958.8 * math.asin(math.sqrt(h))


class Nominatim:
    """Rate-limited (1 request/second) Nominatim search."""
    def __init__(self):
        self.last = 0

    def search(self, text, cc):
        wait = 1.1 - (time.time() - self.last)
        if wait > 0:
            time.sleep(wait)
        self.last = time.time()
        url = 'https://nominatim.openstreetmap.org/search?' + urllib.parse.urlencode(
            {'q': text, 'format': 'jsonv2', 'addressdetails': 1, 'limit': 3, 'countrycodes': cc})
        for _ in range(3):
            try:
                return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=30))
            except Exception:
                time.sleep(5)
        return []


def done_ids(path):
    return {json.loads(l)['id'] for l in open(path)} if os.path.exists(path) else set()


# ---------------------------------------------------------------- 1. export
def cmd_export(a):
    eng = json.dumps({'facets': [], 'mode': 'row-based'})
    d = refine(f'/command/core/get-rows?project={project()}&start=0&limit=1000000', {'engine': eng}, csrf=True)
    json.dump(d, open('allrows.json', 'w'))
    print(len(d['rows']), 'rows -> allrows.json')


# ---------------------------------------------------------------- 2. prep
def cmd_prep(a):
    d = json.load(open('allrows.json'))
    seen = {}
    for r in d['rows']:
        country = cell(r, 3)
        if country in TARGETS:
            loc, state, clean = cell(r, 5), cell(r, 4), cell(r, 15)   # Location, State, "Location + State"
            if not loc and not clean:
                continue
            seen.setdefault((TARGETS[country], state, loc), clean)
    out = [{'cc': c, 'state': s, 'loc': l, 'clean': e} for (c, s, l), e in seen.items()]
    json.dump(out, open('unique.json', 'w'))
    print(len(out), 'unique (country, state, location) -> unique.json')


# ---------------------------------------------------------------- 3. geocode
ABBR = {'nsw': 'New South Wales', 'qld': 'Queensland', 'vic': 'Victoria', 'sa': 'South Australia',
        'wa': 'Western Australia', 'nt': 'Northern Territory', 'tas': 'Tasmania', 'act': 'Australian Capital Territory'}
KNOWN = ['New South Wales', 'Queensland', 'Victoria', 'South Australia', 'Western Australia', 'Northern Territory',
         'Tasmania', 'Australian Capital Territory', 'Eastern Cape', 'Western Cape', 'KwaZulu-Natal', 'Northern Cape',
         'Free State', 'Gauteng', 'Limpopo', 'Mpumalanga', 'North West', 'Alabama', 'Alaska', 'Arizona', 'Arkansas',
         'California', 'Colorado', 'Connecticut', 'Delaware', 'Florida', 'Georgia', 'Hawaii', 'Idaho', 'Illinois',
         'Indiana', 'Iowa', 'Kansas', 'Kentucky', 'Louisiana', 'Maine', 'Maryland', 'Massachusetts', 'Michigan',
         'Minnesota', 'Mississippi', 'Missouri', 'Montana', 'Nebraska', 'Nevada', 'New Hampshire', 'New Jersey',
         'New Mexico', 'New York', 'North Carolina', 'North Dakota', 'Ohio', 'Oklahoma', 'Oregon', 'Pennsylvania',
         'Rhode Island', 'South Carolina', 'South Dakota', 'Tennessee', 'Texas', 'Utah', 'Vermont', 'Virginia',
         'Washington', 'West Virginia', 'Wisconsin', 'Wyoming', 'Puerto Rico', 'Guam']


def canon_state(st):
    """Full state/province name from an abbreviation or a messy string ('Sonoma County California'), else None."""
    t = st.strip()
    if t.lower().rstrip('.') in ABBR:
        return ABBR[t.lower().rstrip('.')]
    hits = [k for k in KNOWN if k.lower() in t.lower()]
    return max(hits, key=len) if hits else None


def simplify(s):
    s = re.sub(r'\(.*?\)', '', s)
    return re.split(r'[,;]| near | off | at ', s)[0].strip()


def cmd_geocode(a):
    U = json.load(open('unique.json'))
    done, nom = done_ids('geo.jsonl'), Nominatim()
    with open('geo.jsonl', 'a') as out:
        for i, u in enumerate(U):
            if i in done:
                continue
            variants = []
            for s in (u['clean'], u['loc'], simplify(u['loc'])):
                if s and s not in variants:
                    variants.append(s)
            res, used = None, None
            for s in variants:
                text = f"{s}, {u['state']}"
                hits = nom.search(text, u['cc'])
                cs = canon_state(u['state'])
                hits = [x for x in hits if not cs or cs.lower() in x.get('display_name', '').lower()]
                if hits:
                    res, used = hits, text
                    break
            out.write(json.dumps({'id': i, 'query': used, 'results': res or []}) + '\n')
            out.flush()


def cmd_retry(a):
    """Retry failed geocodes with the review agents' rewritten queries (review/out_*.json)."""
    U = json.load(open('unique.json'))
    failed = {json.loads(l)['id'] for l in open('geo.jsonl') if not json.loads(l)['results']}
    rev = {}
    for f in sorted(glob.glob('review/out_*.json')):
        for r in json.load(open(f)):
            if r['id'] in failed:
                rev[r['id']] = r
    done, nom = done_ids('retry.jsonl'), Nominatim()
    with open('retry.jsonl', 'a') as out:
        for i, r in rev.items():
            if i in done:
                continue
            u, res, used = U[i], [], None
            cs = (r.get('canon_state') or '').lower()
            for s in r.get('queries', []):
                text = f"{s}, {r.get('canon_state') or u['state']}"
                hits = [y for y in nom.search(text, u['cc']) if not cs or cs in y.get('display_name', '').lower()]
                if hits:
                    res, used = hits, text
                    break
            out.write(json.dumps({'id': i, 'query': used, 'confidence': r.get('confidence'), 'results': res}) + '\n')
            out.flush()


# ---------------------------------------------------------------- 4. candidate cities (GeoNames)
def geonames_rows(gdir, cc):
    with open(f'{gdir}/{cc}.txt', encoding='utf8') as f:
        for l in csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            if l[6] == 'P':          # populated places only
                yield l


def cmd_places(a):
    """Tier 1: population >= 5000 or a regional seat. Tier 2: population >= 500 (all territory places;
    mainland places only within 100 miles of a location whose nearest tier-1 city is > 25 miles away)."""
    out = []
    if a.tier == 1:
        for cc in ('US', 'AU', 'ZA'):
            for l in geonames_rows(a.geonames, cc):
                if int(l[14] or 0) >= 5000 or l[7] in ADMIN_SEATS:
                    out.append([l[0], l[1], cc, l[10], l[4], l[5], l[7], int(l[14] or 0)])
        path = 'places.tsv'
    else:
        have = {r['geonameid'] for r in csv.DictReader(open('places_qid.tsv'), delimiter='\t')}
        remote = [(x['lat'], x['lon']) for x in json.load(open('nearest.json')) if x['miles'] > 25]
        for cc in ('GU', 'PR', 'VI', 'AS', 'UM', 'CC', 'NF', 'US', 'AU', 'ZA'):
            territory = cc not in ('US', 'AU', 'ZA')
            for l in geonames_rows(a.geonames, cc):
                if l[0] in have:
                    continue
                pop, lat, lon = int(l[14] or 0), float(l[4]), float(l[5])
                if territory:
                    ok = pop >= 500 or l[7] in ADMIN_SEATS
                else:
                    ok = pop >= 500 and any(abs(lat - x) < 1.5 and abs(lon - y) < 2 and hav(lat, lon, x, y) < 100
                                            for x, y in remote)
                if ok:
                    out.append([l[0], l[1], cc, l[10], l[4], l[5], l[7], pop])
        os.makedirs('tier2', exist_ok=True)
        path = 'tier2/places.tsv'
    with open(path, 'w') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['geonameid', 'name', 'cc', 'admin1', 'lat', 'lon', 'fcode', 'pop'])
        w.writerows(out)
    print(len(out), 'places ->', path)


# ---------------------------------------------------------------- 5. Wikidata QIDs for the candidate cities
def wikidata_http(req, tries=6):
    delay = 5
    for _ in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                ra = e.headers.get('Retry-After')
                time.sleep(int(ra) if ra and ra.isdigit() else delay)
                delay *= 2
            else:
                raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(delay)
            delay *= 2
    raise RuntimeError('retries exhausted')


def sparql(q):
    data = urllib.parse.urlencode({'query': q, 'format': 'json'}).encode()
    req = urllib.request.Request('https://query.wikidata.org/sparql', data=data,
                                 headers={'User-Agent': UA, 'Accept': 'application/sparql-results+json'})
    return wikidata_http(req)['results']['bindings']


def wikidata_api(**p):
    p['format'] = 'json'
    return wikidata_http(urllib.request.Request('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode(p),
                                                headers={'User-Agent': UA}))


def cmd_qids(a):
    """Phase 1: GeoNames ID -> QID via P1566. Phase 2 (unless --no-name-search): name search accepted only if
    exactly one candidate has coordinates within 0.1 degree of the GeoNames point."""
    rows = list(csv.DictReader(open(os.path.join(a.subdir, 'places.tsv'), encoding='utf-8'), delimiter='\t'))
    qid, method, problems = {}, {}, []
    ids = [r['geonameid'] for r in rows]
    for i in range(0, len(ids), 400):
        q = 'SELECT ?gn ?item WHERE { VALUES ?gn { %s } ?item wdt:P1566 ?gn . }' % ' '.join('"%s"' % x for x in ids[i:i + 400])
        try:
            for x in sparql(q):
                g, it = x['gn']['value'], x['item']['value'].rsplit('/', 1)[1]
                if g not in qid:
                    qid[g], method[g] = it, 'geonames_id'
        except Exception as e:
            problems.append('batch %d failed: %r' % (i, e))
        print('phase1', i, len(qid), flush=True)
        time.sleep(2)
    todo = [] if a.no_name_search else [r for r in rows if r['geonameid'] not in qid]
    near = lambda p, k: abs(p[0] - k[0]) <= 0.1 and abs(p[1] - k[1]) <= 0.1
    for i in range(0, len(todo), 20):
        chunk, cands = todo[i:i + 20], {}
        for r in chunk:
            try:
                res = wikidata_api(action='wbsearchentities', search=r['name'], language='en', type='item', limit=5)
                cands[r['geonameid']] = [s['id'] for s in res.get('search', [])]
            except Exception as e:
                cands[r['geonameid']] = []
                problems.append('search %s failed: %r' % (r['name'], e))
            time.sleep(1)
        allq, coords = sorted({c for v in cands.values() for c in v}), {}
        if allq:
            q = 'SELECT ?item ?c WHERE { VALUES ?item { %s } ?item wdt:P625 ?c . }' % ' '.join('wd:' + c for c in allq)
            try:
                for x in sparql(q):
                    v = x['c']['value']                      # Point(lon lat)
                    lon, lat = v[v.index('(') + 1:-1].split()
                    coords.setdefault(x['item']['value'].rsplit('/', 1)[1], []).append((float(lat), float(lon)))
            except Exception as e:
                problems.append('coord batch %d failed: %r' % (i, e))
            time.sleep(2)
        for r in chunk:
            p = (float(r['lat']), float(r['lon']))
            hits = [c for c in cands[r['geonameid']] if any(near(p, k) for k in coords.get(c, []))]
            if len(hits) == 1:
                qid[r['geonameid']], method[r['geonameid']] = hits[0], 'name_search'
        print('phase2', i, flush=True)
    fields = list(rows[0].keys()) + ['qid', 'qid_method']
    with open(os.path.join(a.subdir, 'places_qid.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(fields)
        for r in rows:
            g = r['geonameid']
            w.writerow([r[k] for k in fields[:-2]] + [qid.get(g, ''), method.get(g, 'none')])
    print(collections.Counter((r['cc'], method.get(r['geonameid'], 'none')) for r in rows))
    print('problems:', problems)


# ---------------------------------------------------------------- 6. nearest city
def load_places(path, drop):
    out = []
    for p in csv.DictReader(open(path), delimiter='\t'):
        if p['geonameid'] in drop:
            p['qid'], p['qid_method'] = '', 'rejected_spotcheck'
        p['lat'], p['lon'], p['pop'] = float(p['lat']), float(p['lon']), int(p['pop'])
        p['tier'] = 1 if (p['pop'] >= 5000 or p['fcode'] in ADMIN_SEATS) else 2
        out.append(p)
    return out


def cmd_nearest(a):
    U = json.load(open('unique.json'))
    drop = set()
    if os.path.exists('qid_check.json'):
        drop = {str(x['geonameid']) for x in json.load(open('qid_check.json')) if x['verdict'] == 'suspect'}
    P = load_places('places_qid.tsv', drop)
    if os.path.exists('tier2/places_qid.tsv'):
        P += load_places('tier2/places_qid.tsv', drop)
    T1 = [p for p in P if p['tier'] == 1]

    def nearest(pool, lat, lon, need_qid=False):
        return min(((hav(lat, lon, p['lat'], p['lon']), i, p) for i, p in enumerate(pool) if not need_qid or p['qid']))[::2]

    rows = [json.loads(l) for l in open('geo.jsonl')]
    if os.path.exists('retry.jsonl'):
        for l in open('retry.jsonl'):
            r = json.loads(l)
            if r['results']:
                r['stage'] = 'retry'
                rows.append(r)
    out, seen = [], set()
    for r in rows:
        if not r['results'] or r['id'] in seen:
            continue
        seen.add(r['id'])
        u, g = U[r['id']], r['results'][0]
        lat, lon = float(g['lat']), float(g['lon'])
        d, p = nearest(T1, lat, lon)
        flag = 'ok'
        if d > 25:                                  # remote: allow towns of 500+ that have a QID
            d2, p2 = nearest(P, lat, lon, need_qid=True)
            if d2 < d:
                d, p, flag = d2, p2, 'remote_small_town'
            else:
                flag = 'remote'
        elif not p['qid']:                          # nearest city has no QID: use a close one that does
            d2, p2 = nearest(T1, lat, lon, need_qid=True)
            if d2 <= d + 5:
                d, p, flag = d2, p2, 'qid_fallback'
            else:
                flag = 'no_qid'
        conf = 'high' if r.get('stage', 'first') == 'first' else (r.get('confidence') or 'low')
        out.append({'id': r['id'], 'cc': u['cc'], 'state': u['state'], 'loc': u['loc'], 'matched': g['display_name'],
                    'lat': lat, 'lon': lon, 'geo_source': 'OSM Nominatim', 'geo_conf': conf, 'city': p['name'],
                    'city_admin1': p['admin1'], 'city_cc': p['cc'], 'city_tier': p['tier'], 'miles': round(d, 1),
                    'qid': p['qid'], 'qid_method': p['qid_method'], 'flag': flag})
    json.dump(out, open('final.json', 'w'))
    json.dump(out, open('nearest.json', 'w'))       # used by `places --tier 2`
    print(len(out), dict(collections.Counter(x['flag'] for x in out)))
    print('median miles', sorted(x['miles'] for x in out)[len(out) // 2], '| >25mi', sum(x['miles'] > 25 for x in out),
          '| blank qid', sum(not x['qid'] for x in out))


# ---------------------------------------------------------------- 7. OpenRefine write-back
NEW_COLS = [('Geo Matched Place', 'matched'), ('Geo Latitude', 'lat'), ('Geo Longitude', 'lon'),
            ('Geo Source', 'geo_source'), ('Geo Confidence', 'geo_conf'), ('Nearest City', 'city'),
            ('Distance to City (mi)', 'miles'), (QID_COL, 'qid'), ('City Match Flag', 'flag')]


def cmd_build_ops(a):
    """Build an OpenRefine recipe: a temporary key column (Country|State|Location), one new column per field filled
    with value-to-value edits, then drop the key and convert numeric columns."""
    U = json.load(open('unique.json'))
    F = {x['id']: x for x in json.load(open('final.json'))}
    uid = {(u['cc'], u['state'], u['loc']): i for i, u in enumerate(U)}
    keys = {}
    for r in json.load(open('allrows.json'))['rows']:
        c = cell(r, 3)
        if c in TARGETS:
            i = uid.get((TARGETS[c], cell(r, 4), cell(r, 5)))
            keys[f'{c}|{cell(r, 4)}|{cell(r, 5)}'] = F.get(i) if i is not None else None
    print(len(keys), 'keys;', sum(1 for x in keys.values() if x), 'with results')
    grel = ('if(or(cells["Country"]==null, cells["Location"]==null), "", if(inArray(["Usa","Australia","South Africa"], '
            'trim(cells["Country"].value)), trim(cells["Country"].value)+"|"+trim(if(cells["State"]==null,"",'
            'cells["State"].value))+"|"+trim(cells["Location"].value), ""))')
    base = {'engineConfig': {'facets': [], 'mode': 'row-based'}}
    n = int(os.environ.get('FIRST_NEW_COLUMN_INDEX', 16))   # the dataset has 16 columns; new ones go after them
    ops = [dict(base, op='core/column-addition', baseColumnName='Location', expression='grel:' + grel,
                onError='set-to-blank', newColumnName='_key', columnInsertIndex=n, description='temp key')]
    idx = n + 1
    for name, field in NEW_COLS:
        ops.append(dict(base, op='core/column-addition', baseColumnName='_key', expression='grel:value',
                        onError='set-to-blank', newColumnName=name, columnInsertIndex=idx, description='Add ' + name))
        idx += 1
        groups = {}
        for k, x in keys.items():
            groups.setdefault('' if not x or x[field] is None else str(x[field]), []).append(k)
        edits = [dict(fromBlank=False, fromError=False, **{'from': ks, 'to': to}) for to, ks in groups.items()]
        ops.append(dict(base, op='core/mass-edit', columnName=name, expression='value', edits=edits,
                        description='Fill ' + name))
    ops.append({'op': 'core/column-removal', 'columnName': '_key', 'description': 'drop temp key'})
    for c in ('Geo Latitude', 'Geo Longitude', 'Distance to City (mi)'):
        ops.append(dict(base, op='core/text-transform', columnName=c, expression="grel:if(value=='',value,toNumber(value))",
                        onError='keep-original', repeat=False, repeatCount=10, description='Convert %s to number' % c))
    json.dump(ops, open('ops.json', 'w'))
    print(len(ops), 'operations ->', 'ops.json')


def cmd_apply(a):
    res = refine('/command/core/apply-operations', {'project': project(), 'operations': open('ops.json').read()}, csrf=True)
    print(res.get('code'), res.get('message') or '')


def judgment_counts(pid):
    eng = {'facets': [{'type': 'list', 'name': 'j', 'columnName': QID_COL, 'expression': 'grel:cell.recon.judgment',
                       'omitBlank': False, 'omitError': False, 'selection': [], 'selectBlank': False,
                       'selectError': False, 'invert': False}], 'mode': 'row-based'}
    d = refine('/command/core/compute-facets', {'project': pid, 'engine': json.dumps(eng)}, csrf=True)
    return {c['v']['v']: c['c'] for c in d['facets'][0]['choices']}


def cmd_match_qids(a):
    """After reconciling the QID column, mark every cell as matched to its own QID (one "match all cells to this
    topic" operation per distinct QID, labelled with Wikidata's English label). Idempotent."""
    pid = project()
    cols = {c['name']: c['cellIndex'] for c in refine('/command/core/get-models?project=' + pid)['columnModel']['columns']}
    qi, ni = cols[QID_COL], cols[CITY_COL]
    rows = refine(f'/command/core/get-rows?project={pid}&start=0&limit=1000000',
                  {'engine': json.dumps({'facets': [], 'mode': 'row-based'})}, csrf=True)['rows']
    fallback = {}
    for r in rows:
        c = r['cells']
        if len(c) > qi and c[qi] and c[qi].get('v'):
            fallback[c[qi]['v']] = (c[ni] or {}).get('v') if len(c) > ni else None
    ids = sorted(fallback)
    print(len(ids), 'distinct QIDs; before:', judgment_counts(pid))
    labels = {}
    for i in range(0, len(ids), 50):
        for _ in range(4):
            try:
                r = wikidata_api(action='wbgetentities', ids='|'.join(ids[i:i + 50]), props='labels', languages='en', redirects='yes')
                break
            except Exception:
                time.sleep(4)
        else:
            continue
        for e in r.get('entities', {}).values():
            labels[e.get('id')] = e.get('labels', {}).get('en', {}).get('value')
        time.sleep(1.2)
    ops = []
    for q in ids:
        name = labels.get(q) or fallback[q] or q
        eng = {'facets': [{'type': 'list', 'name': QID_COL, 'columnName': QID_COL, 'expression': 'value',
                           'omitBlank': False, 'omitError': False, 'selection': [{'v': {'v': q, 'l': q}}],
                           'selectBlank': False, 'selectError': False, 'invert': False}], 'mode': 'row-based'}
        ops.append({'op': 'core/recon-match-specific-topic-to-cells', 'engineConfig': eng, 'columnName': QID_COL,
                    'match': {'id': q, 'name': name, 'types': [], 'score': 100.0},
                    'identifierSpace': 'http://www.wikidata.org/entity/',
                    'schemaSpace': 'http://www.wikidata.org/prop/direct/',
                    'description': f'Match cells in column {QID_COL} to {name} ({q})'})
    for i in range(0, len(ops), a.batch):
        res = refine('/command/core/apply-operations', {'project': pid, 'operations': json.dumps(ops[i:i + a.batch])}, csrf=True)
        if res.get('code') != 'ok':
            sys.exit('batch failed: %s' % res.get('message'))
        print('applied', min(i + a.batch, len(ops)), 'of', len(ops), flush=True)
    print('after:', judgment_counts(pid))


# ---------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dir', default='.', help='working directory for all intermediate files')
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name, fn in (('export', cmd_export), ('prep', cmd_prep), ('geocode', cmd_geocode), ('retry', cmd_retry),
                     ('nearest', cmd_nearest), ('build-ops', cmd_build_ops), ('apply', cmd_apply)):
        sub.add_parser(name).set_defaults(fn=fn)
    p = sub.add_parser('places'); p.set_defaults(fn=cmd_places)
    p.add_argument('--geonames', required=True, help='directory with the unzipped GeoNames .txt dumps')
    p.add_argument('--tier', type=int, choices=(1, 2), required=True)
    p = sub.add_parser('qids'); p.set_defaults(fn=cmd_qids)
    p.add_argument('--subdir', default='.', help="'.' for tier 1, 'tier2' for tier 2")
    p.add_argument('--no-name-search', action='store_true', help='GeoNames-ID lookup only (use for tier 2)')
    p = sub.add_parser('match-qids'); p.set_defaults(fn=cmd_match_qids)
    p.add_argument('--batch', type=int, default=50, help='operations per request')
    a = ap.parse_args()
    os.makedirs(a.dir, exist_ok=True)
    os.chdir(a.dir)
    a.fn(a)


if __name__ == '__main__':
    main()
