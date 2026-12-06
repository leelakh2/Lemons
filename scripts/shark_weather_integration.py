#!/usr/bin/env python3
"""Integrate shark-attack, hurricane-track and monthly temperature data by location and date.

Research question: are changes in weather (storms, temperature) related to changes in shark attack frequency?

Inputs (three OpenRefine projects, read through the local API; standard library only)
  shark   Shark Attack Data, already carrying `Geo Latitude`/`Geo Longitude` columns
  hurr    storm track points: SID, SEASON, NAME, ISO_TIME, BASIN, LAT, LON, USA_WIND, USA_SSHS, SSHS_LABEL, DIST2LAND
  temp    GHCN-monthly style, one row per station-year: STATION_ID, nearest_city, LAT, LON, YEAR, JAN..DEC (deg C)
  places  places_qid.tsv + tier2/places_qid.tsv (GeoNames populated places with admin1 codes); used only to say
          which state/province a station or storm point is in

Scope: only rows whose Country is Usa, Australia or South Africa. All other rows are left blank.

Rules
  Event date     parsed from `Date` + `Year`. Precision: day | month | year | reported (a report date, not the
                 incident date: no weather match) | unknown. If `Date` and `Year` disagree, `Year` wins
                 and the precision is suffixed " (year conflict)".
  Temperature    nearest station (<= 100 km, great circle) that has a value for the attack's year and month.
                 Anomaly = that value minus the station's mean for the same calendar month over all its years
                 (only if it has >= 10 years). Needs day or month precision.
  Storms         storm track points within 500 km AND +/- 7 days of the attack date (day precision only).
                 The reported storm is the one with the closest point; Count = distinct storms in the window.
                 Left blank (not "N") if the +/- 7 day window runs past the end of the storm file, or overlaps
                 January-April 2025, for which the storm file has no points (see STORM_GAPS).
  Frequency      one row per state/province per month, 1945-01 up to the last month with an attack, for every
                 region that has at least one attack since 1945. Months without attacks have count 0.
                 Region of an attack = its `State` text, else the admin1 of the nearest populated place.
                 Region of a station / storm point = admin1 of the nearest populated place (storm points
                 farther than 100 km from any place are ignored).

KNOWN LIMITATIONS
  * Check the storm file's DIST2LAND: if every row is 0, it holds only over-land points, so offshore storms are
    missed. The script prints a warning in that case.
  * Temperatures are monthly air temperatures at land stations, not daily values or sea temperatures.
  * Attack counts also change with population, beach use and reporting. Correlation is not causation.

Row deletion
  Removes every row of the shark project whose Country is not Usa, Australia or South Africa, including rows
  with a blank Country and completely empty rows. American Samoa and Us Virgin Islands are separate Country
  values, so they are removed too. A copy of the data is saved to outputs/ first.

Usage (run in this order to replicate)
  python3 shark_weather_integration.py build    # read the projects, write outputs/ (changes nothing in OpenRefine)
  python3 shark_weather_integration.py apply    # add the new columns to the shark project
  python3 shark_weather_integration.py verify   # re-read the project and compare it with outputs/
  python3 shark_weather_integration.py delete   # remove the other-country rows
  python3 shark_weather_integration.py build    # again: row numbers change after deleting
  python3 shark_weather_integration.py verify   # again
Changes made in OpenRefine can be undone from its Undo/Redo tab.
Environment: HOST, SHARK_PROJECT, HURR_PROJECT, TEMP_PROJECT, PLACES_DIR (defaults below).
"""
import bisect, collections, csv, datetime as dt, io, json, math, os, re, sys, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.environ.get('HOST', 'http://127.0.0.1:3333')
SHARK = os.environ.get('SHARK_PROJECT', '1901919769536')
HURR = os.environ.get('HURR_PROJECT', '2045187819347')
TEMP = os.environ.get('TEMP_PROJECT', '2260905052877')
PLACES_DIR = os.environ.get('PLACES_DIR', os.path.join(HERE, '..', 'data'))
OUT = os.path.join(HERE, 'outputs')

COUNTRIES = {'Usa': 'US', 'Australia': 'AU', 'South Africa': 'ZA'}
TEMP_MAX_KM, STORM_MAX_KM, STORM_DAYS, MIN_BASELINE_YEARS, FIRST_YEAR = 100, 500, 7, 10, 1945
# months with no points at all in the storm file although peak season: treated as missing data, not 'no storm'
STORM_GAPS = [(dt.date(2025, 1, 1), dt.date(2025, 4, 30))]
MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()

NEW_COLUMNS = ['Event Date', 'Date Precision', 'Temp Station ID', 'Temp Station Distance (km)', 'Month Temp (C)',
               'Temp Anomaly (C)', 'Temp Baseline Years', 'Storm Nearby', 'Storm Count', 'Nearest Storm ID',
               'Nearest Storm Name', 'Storm Distance (km)', 'Storm Days From Attack', 'Storm Wind (kt)', 'Storm Category']
NUMERIC = ['Temp Station Distance (km)', 'Month Temp (C)', 'Temp Anomaly (C)', 'Temp Baseline Years', 'Storm Count',
           'Storm Distance (km)', 'Storm Days From Attack', 'Storm Wind (kt)']

US_STATES = dict(zip(
    'AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK '
    'OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split(),
    'Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|District of Columbia|Florida|Georgia|'
    'Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|'
    'Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|'
    'North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|'
    'Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming'.split('|')))
AU_ADMIN = {'01': 'Australian Capital Territory', '02': 'New South Wales', '03': 'Northern Territory',
            '04': 'Queensland', '05': 'South Australia', '06': 'Tasmania', '07': 'Victoria', '08': 'Western Australia'}
ZA_ADMIN = {'02': 'KwaZulu-Natal', '03': 'Free State', '05': 'Eastern Cape', '06': 'Gauteng', '07': 'Mpumalanga',
            '08': 'Northern Cape', '09': 'Limpopo', '10': 'North West', '11': 'Western Cape'}
TERRITORIES = {'PR': 'Puerto Rico', 'GU': 'Guam', 'VI': 'US Virgin Islands', 'AS': 'American Samoa'}
STATE_NAMES = {'US': list(US_STATES.values()) + list(TERRITORIES.values()),
               'AU': list(AU_ADMIN.values()), 'ZA': list(ZA_ADMIN.values())}
AU_ABBR = {'nsw': 'New South Wales', 'qld': 'Queensland', 'vic': 'Victoria', 'sa': 'South Australia',
           'wa': 'Western Australia', 'nt': 'Northern Territory', 'tas': 'Tasmania', 'act': 'Australian Capital Territory'}


# ------------------------------------------------------------ OpenRefine API
def refine(path, data=None, csrf=False, raw=False):
    url = HOST + path
    if csrf:
        tok = json.load(urllib.request.urlopen(HOST + '/command/core/get-csrf-token'))['token']
        url += ('&' if '?' in url else '?') + 'csrf_token=' + tok
    body = urllib.parse.urlencode(data).encode() if data else None
    with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=900) as r:
        return r.read() if raw else json.load(r)


ROW_MODE = json.dumps({'facets': [], 'mode': 'row-based'})


def columns(pid):
    return {c['name']: c['cellIndex'] for c in refine('/command/core/get-models?project=' + pid)['columnModel']['columns']}


def shark_rows():
    """[(row_index, {column: text})] straight from the project, so row indexes are exact."""
    cols = columns(SHARK)
    data = refine(f'/command/core/get-rows?project={SHARK}&start=0&limit=1000000', {'engine': ROW_MODE}, csrf=True)
    out = []
    for r in data['rows']:
        cells = r['cells']
        row = {}
        for name, i in cols.items():
            v = (cells[i] or {}).get('v') if i < len(cells) and cells[i] else None
            row[name] = '' if v is None else str(v)
        out.append((r['i'], row))
    return out


def table(pid):
    raw = refine('/command/core/export-rows', {'project': pid, 'format': 'tsv', 'engine': ROW_MODE}, csrf=True, raw=True)
    rd = csv.reader(io.StringIO(raw.decode('utf8')), delimiter='\t', quoting=csv.QUOTE_NONE)
    head = next(rd)
    return [dict(zip(head, r)) for r in rd if any(c.strip() for c in r)]


# ------------------------------------------------------------ helpers
def km(a, b, c, d):
    a, b, c, d = map(math.radians, (a, b, c, d))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


class Grid:
    """1-degree buckets for radius searches (handles the date line)."""
    def __init__(self):
        self.g = collections.defaultdict(list)

    def add(self, lat, lon, item):
        self.g[(math.floor(lat), math.floor(lon) % 360)].append((lat, lon, item))

    def nearest(self, lat, lon, max_km):
        dlat = int(max_km / 111) + 1
        dlon = int(max_km / (111 * max(math.cos(math.radians(min(abs(lat) + dlat, 85))), 0.08))) + 1
        best = None
        for y in range(math.floor(lat) - dlat, math.floor(lat) + dlat + 1):
            for x in range(math.floor(lon) - dlon, math.floor(lon) + dlon + 1):
                for a, o, item in self.g.get((y, x % 360), ()):
                    d = km(lat, lon, a, o)
                    if d <= max_km and (best is None or d < best[0]):
                        best = (d, item)
        return best


def parse_date(date, year):
    """-> (year|None, month|None, day|None, precision)"""
    s = date.strip().lower()
    y = int(year[:4]) if re.fullmatch(r'\d{4}(\.0)?', year.strip()) and int(year[:4]) > 0 else None
    month = day = text_year = None
    iso = re.match(r'(\d{4})-(\d\d)-(\d\d)', s)
    if iso:
        text_year, month, day = map(int, iso.groups())
    else:
        found = {m for m in re.findall(r'(?<![a-z])(' + '|'.join(MONTHS) + ')', s)}
        if len(found) == 1:
            month = MONTHS.index(found.pop()) + 1
            m = re.search(r'(?<!\d)(\d{1,2})(?:st|nd|rd|th)?[\s\-.]*(?:' + MONTHS[month - 1] + ')', s)
            day = int(m.group(1)) if m else None
        t = re.search(r'(?<!\d)(1[5-9]\d\d|20\d\d)(?!\d)', s)
        text_year = int(t.group(1)) if t else None
    conflict = bool(y and text_year and y != text_year)
    y = y or text_year
    if 'report' in s:
        return y, None, None, 'reported'
    if y is None:
        return None, None, None, 'unknown'
    if month and day:
        try:
            dt.date(y, month, day)
        except ValueError:
            day = None
    else:
        day = None
    precision = 'day' if day else 'month' if month else 'year'
    return y, month, day, precision + (' (year conflict)' if conflict else '')


def region_from_text(cc, state):
    t = state.strip().lower()
    if cc == 'AU' and t.rstrip('.') in AU_ABBR:
        return AU_ABBR[t.rstrip('.')]
    hits = [n for n in STATE_NAMES[cc] if n.lower() in t]
    return max(hits, key=len) if hits else None


def place_grid():
    grid = Grid()
    for f in ('places_qid.tsv', os.path.join('tier2', 'places_qid.tsv')):
        for p in csv.DictReader(open(os.path.join(PLACES_DIR, f), encoding='utf8'), delimiter='\t'):
            cc, a = p['cc'], p['admin1']
            if cc == 'US':
                reg = ('US', US_STATES.get(a))
            elif cc in TERRITORIES:
                reg = ('US', TERRITORIES[cc])
            elif cc == 'AU':
                reg = ('AU', AU_ADMIN.get(a))
            elif cc == 'ZA':
                reg = ('ZA', ZA_ADMIN.get(a))
            else:
                continue
            if reg[1]:
                grid.add(float(p['lat']), float(p['lon']), reg)
    return grid


# ------------------------------------------------------------ build
def build():
    os.makedirs(OUT, exist_ok=True)
    print('reading projects ...', flush=True)
    sharks, hurr, temp = shark_rows(), table(HURR), table(TEMP)
    places = place_grid()

    # temperature: station metadata, monthly values, station climatology
    stations, value, hist = {}, collections.defaultdict(Grid), collections.defaultdict(list)
    for r in temp:
        sid, y = r['STATION_ID'], int(r['YEAR'])
        lat, lon = float(r['LAT']), float(r['LON'])
        stations[sid] = (lat, lon)
        for m, name in enumerate(MONTHS, 1):
            v = r.get(name.upper(), '').strip()
            if v:
                v = float(v)
                value[(y, m)].add(lat, lon, (sid, v))
                hist[(sid, m)].append(v)
    normal = {k: (sum(v) / len(v), len(v)) for k, v in hist.items() if len(v) >= MIN_BASELINE_YEARS}
    print(f'temperature: {len(temp):,} station-years, {len(stations):,} stations')

    # storms: points bucketed by day
    by_day = collections.defaultdict(list)
    for r in hurr:
        by_day[dt.date.fromisoformat(r['ISO_TIME'][:10])].append((float(r['LAT']), float(r['LON']), r))
    storm_end = max(by_day)
    over_land = sum(r['DIST2LAND'].strip() == '0' for r in hurr)
    print(f'storms: {len(hurr):,} points, {len({r["SID"] for r in hurr}):,} storms, through {storm_end}')
    if over_land == len(hurr):
        print('WARNING: every storm point has DIST2LAND=0 - the file holds only over-land points; offshore storms are missed.')

    matches, attacks = {}, []
    for idx, r in sharks:
        country = r.get('Country', '').strip()
        if country not in COUNTRIES:
            continue
        cc = COUNTRIES[country]
        y, m, d, precision = parse_date(r.get('Date', ''), r.get('Year', ''))
        rec = dict.fromkeys(NEW_COLUMNS, '')
        rec['Event Date'] = f'{y:04d}-{m:02d}-{d:02d}' if d else f'{y:04d}-{m:02d}' if m else f'{y:04d}' if y else ''
        rec['Date Precision'] = precision
        try:
            lat, lon = float(r['Geo Latitude']), float(r['Geo Longitude'])
        except (KeyError, ValueError):
            lat = lon = None

        if lat is not None and y and m and y >= FIRST_YEAR:
            hit = value[(y, m)].nearest(lat, lon, TEMP_MAX_KM) if (y, m) in value else None
            if hit:
                dist, (sid, v) = hit
                rec.update({'Temp Station ID': sid, 'Temp Station Distance (km)': round(dist, 1), 'Month Temp (C)': v})
                if (sid, m) in normal:
                    mean, n = normal[(sid, m)]
                    rec.update({'Temp Anomaly (C)': round(v - mean, 2), 'Temp Baseline Years': n})

        if lat is not None and d and y >= FIRST_YEAR:
            day = dt.date(y, m, d)
            if day + dt.timedelta(STORM_DAYS) <= storm_end:
                near = []            # (distance, |days|, signed days, point)
                for off in range(-STORM_DAYS, STORM_DAYS + 1):
                    for a, o, p in by_day.get(day + dt.timedelta(off), ()):
                        if abs(a - lat) <= STORM_MAX_KM / 110:
                            dist = km(lat, lon, a, o)
                            if dist <= STORM_MAX_KM:
                                near.append((dist, abs(off), off, p))
                lo, hi = day - dt.timedelta(STORM_DAYS), day + dt.timedelta(STORM_DAYS)
                in_gap = any(lo <= b and hi >= a for a, b in STORM_GAPS)
                if near or not in_gap:             # inside a data gap an absence of points proves nothing
                    rec['Storm Nearby'] = 'Y' if near else 'N'
                    rec['Storm Count'] = len({n[3]['SID'] for n in near})
                if near:
                    dist, _, off, p = min(near, key=lambda n: n[:2])
                    rec.update({'Nearest Storm ID': p['SID'], 'Nearest Storm Name': p['NAME'],
                                'Storm Distance (km)': round(dist, 1), 'Storm Days From Attack': off,
                                'Storm Wind (kt)': p['USA_WIND'].strip(), 'Storm Category': p['SSHS_LABEL']})
        matches[idx] = rec

        region = region_from_text(cc, r.get('State', ''))
        if not region and lat is not None:
            near = places.nearest(lat, lon, 300)
            region = near[1][1] if near and near[1][0] == cc else None
        attacks.append({'cc': cc, 'region': region, 'y': y, 'm': m, 'type': r.get('Type', '').strip().lower(),
                        'fatal': r.get('Fatal Y/N', '').strip().upper() == 'Y', 'precision': precision})

    # frequency table
    usable = [a for a in attacks if a['region'] and a['y'] and a['y'] >= FIRST_YEAR and a['m']]
    regions = sorted({(a['cc'], a['region']) for a in usable})
    last = max((a['y'], a['m']) for a in usable)
    count = collections.defaultdict(lambda: [0, 0, 0])
    for a in usable:
        c = count[(a['cc'], a['region'], a['y'], a['m'])]
        c[0] += 1
        c[1] += a['type'] == 'unprovoked'
        c[2] += a['fatal']

    station_region = {}
    for sid, (lat, lon) in stations.items():
        near = places.nearest(lat, lon, 300)
        if near:
            station_region[sid] = near[1]
    temps = collections.defaultdict(lambda: [[], []])
    for (y, m), grid in value.items():
        for bucket in grid.g.values():
            for _, _, (sid, v) in bucket:
                reg = station_region.get(sid)
                if reg:
                    t = temps[(reg[0], reg[1], y, m)]
                    t[0].append(v)
                    if (sid, m) in normal:
                        t[1].append(v - normal[(sid, m)][0])

    storms, cache = collections.defaultdict(dict), {}
    for day, pts in by_day.items():
        for lat, lon, p in pts:
            if (lat, lon) not in cache:
                near = places.nearest(lat, lon, 100)
                cache[(lat, lon)] = near[1] if near else None
            reg = cache[(lat, lon)]
            if reg:
                w = float(p['USA_WIND']) if p['USA_WIND'].strip() else None
                s = storms[(reg[0], reg[1], day.year, day.month)]
                s[p['SID']] = max((x for x in (s.get(p['SID']), w) if x is not None), default=None)

    names = {'US': 'Usa', 'AU': 'Australia', 'ZA': 'South Africa'}
    freq = []
    for cc, reg in regions:
        for y in range(FIRST_YEAR, last[0] + 1):
            for m in range(1, 13):
                if (y, m) > last:
                    break
                key = (cc, reg, y, m)
                n, unprov, fatal = count.get(key, (0, 0, 0))
                raw, anom = temps.get(key, ([], []))
                covered = (y, m) <= (storm_end.year, storm_end.month) and not (
                    (y, m) == (storm_end.year, storm_end.month) and storm_end.day < 28)
                covered = covered and not any((a.year, a.month) <= (y, m) <= (b.year, b.month) for a, b in STORM_GAPS)
                s = storms.get(key, {})
                winds = [w for w in s.values() if w is not None]
                freq.append({'country': names[cc], 'region': reg, 'year': y, 'month': m, 'month_start': f'{y}-{m:02d}-01',
                             'attack_count': n, 'unprovoked_count': unprov, 'fatal_count': fatal,
                             'mean_temp_c': round(sum(raw) / len(raw), 2) if raw else '',
                             'mean_temp_anomaly_c': round(sum(anom) / len(anom), 2) if anom else '',
                             'temp_station_count': len(raw),
                             'storm_count': len(s) if covered else '',
                             'max_storm_wind_kt': max(winds) if covered and winds else ''})

    json.dump(matches, open(os.path.join(OUT, 'matches.json'), 'w'))
    with open(os.path.join(OUT, 'region_month_frequency.csv'), 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(freq[0]))
        w.writeheader()
        w.writerows(freq)

    summary = {
        'target_rows': len(matches),
        'date_precision': dict(collections.Counter(r['Date Precision'] for r in matches.values())),
        'rows_with_temperature': sum(r['Temp Station ID'] != '' for r in matches.values()),
        'rows_with_anomaly': sum(r['Temp Anomaly (C)'] != '' for r in matches.values()),
        'rows_storm_checked': sum(r['Storm Nearby'] != '' for r in matches.values()),
        'rows_storm_nearby': sum(r['Storm Nearby'] == 'Y' for r in matches.values()),
        'frequency_rows': len(freq), 'frequency_regions': len(regions),
        'attacks_in_frequency_table': len(usable),
        'target_attacks_since_1945_left_out_of_frequency': sum(1 for a in attacks if a['y'] and a['y'] >= FIRST_YEAR) - len(usable),
        'last_month': f'{last[0]}-{last[1]:02d}',
    }
    json.dump(summary, open(os.path.join(OUT, 'summary.json'), 'w'), indent=2)
    print(json.dumps(summary, indent=2))


# ------------------------------------------------------------ write back to OpenRefine
def apply():
    matches = {int(k): v for k, v in json.load(open(os.path.join(OUT, 'matches.json'))).items()}
    cols = columns(SHARK)
    clash = [c for c in NEW_COLUMNS + ['_rowkey'] if c in cols]
    if clash:
        sys.exit(f'these columns already exist, undo them first: {clash}')
    n = len(cols)
    base = {'engineConfig': {'facets': [], 'mode': 'row-based'}}
    grel = 'grel:if(cells["Country"]==null, "", if(inArray(["Usa","Australia","South Africa"], trim(cells["Country"].value)), "r"+rowIndex, ""))'
    ops = [dict(base, op='core/column-addition', baseColumnName='Country', expression=grel, onError='set-to-blank',
                newColumnName='_rowkey', columnInsertIndex=n, description='temporary row key')]
    for i, name in enumerate(NEW_COLUMNS, 1):
        ops.append(dict(base, op='core/column-addition', baseColumnName='_rowkey', expression='grel:value',
                        onError='set-to-blank', newColumnName=name, columnInsertIndex=n + i, description='Add ' + name))
        groups = collections.defaultdict(list)
        for idx, rec in matches.items():
            groups[str(rec[name])].append(f'r{idx}')
        edits = [{'from': keys, 'fromBlank': False, 'fromError': False, 'to': to} for to, keys in groups.items()]
        ops.append(dict(base, op='core/mass-edit', columnName=name, expression='value', edits=edits, description='Fill ' + name))
    ops.append({'op': 'core/column-removal', 'columnName': '_rowkey', 'description': 'drop temporary row key'})
    for name in NUMERIC:
        ops.append(dict(base, op='core/text-transform', columnName=name, expression="grel:if(value=='',value,toNumber(value))",
                        onError='keep-original', repeat=False, repeatCount=10, description=f'Convert {name} to number'))
    res = refine('/command/core/apply-operations', {'project': SHARK, 'operations': json.dumps(ops)}, csrf=True)
    if res.get('code') != 'ok':
        sys.exit('OpenRefine rejected the operations: %s' % res.get('message'))
    print(f'added {len(NEW_COLUMNS)} columns to project {SHARK}')


def verify():
    matches = {int(k): v for k, v in json.load(open(os.path.join(OUT, 'matches.json'))).items()}
    bad = checked = stray = 0
    for idx, row in shark_rows():
        for name in NEW_COLUMNS:
            got = row.get(name, '')
            if idx not in matches:
                stray += got != ''
                continue
            want = str(matches[idx][name])
            checked += 1
            same = got == want
            if not same and name in NUMERIC and got and want:
                same = abs(float(got) - float(want)) < 1e-9
            bad += not same
    print(f'cells checked: {checked:,} | mismatches: {bad} | filled cells on non-target rows: {stray}')
    # export the integrated dataset (rows that have any data)
    rows = table(SHARK)
    with open(os.path.join(OUT, 'shark_attacks_integrated.tsv'), 'w', encoding='utf8') as f:
        f.write('\t'.join(rows[0]) + '\n')
        for r in rows:
            f.write('\t'.join(r.values()) + '\n')
    print(f'exported {len(rows):,} rows, {len(rows[0])} columns -> outputs/shark_attacks_integrated.tsv')
    sys.exit(1 if bad or stray else 0)


# ------------------------------------------------------------ delete rows outside the three countries
KEEP_EXPR = ('grel:if(isBlank(value), "delete", if(inArray(["Usa","Australia","South Africa"], trim(value)), '
             '"keep", "delete"))')


def country_filter(selected):
    sel = [{'v': {'v': s, 'l': s}} for s in selected]
    return {'facets': [{'type': 'list', 'name': 'c', 'columnName': 'Country', 'expression': KEEP_EXPR,
                        'omitBlank': False, 'omitError': False, 'selection': sel, 'selectBlank': False,
                        'selectError': False, 'invert': False}], 'mode': 'row-based'}


def delete():
    rows = shark_rows()
    keep_before = [r for _, r in rows if r['Country'].strip() in COUNTRIES]
    expected = len(rows) - len(keep_before)
    counts = refine('/command/core/compute-facets', {'project': SHARK, 'engine': json.dumps(country_filter([]))}, csrf=True)
    facet = {c['v']['v']: c['c'] for c in counts['facets'][0]['choices']}
    print('facet:', facet, '| expected to delete:', expected)
    if expected == 0:
        print('nothing to delete')
        return
    if facet.get('delete') != expected:
        sys.exit('facet count differs from expectation; nothing deleted')
    # back up every row that has data before removing anything (never overwrite an earlier backup)
    os.makedirs(OUT, exist_ok=True)
    backup, n = os.path.join(OUT, 'backup_before_delete.tsv'), 1
    while os.path.exists(backup):
        n += 1
        backup = os.path.join(OUT, f'backup_before_delete_{n}.tsv')
    data = table(SHARK)
    with open(backup, 'x', encoding='utf8') as f:
        f.write('\t'.join(data[0]) + '\n')
        for r in data:
            f.write('\t'.join(r.values()) + '\n')
    print('backup ->', backup)
    op = [{'op': 'core/row-removal', 'engineConfig': country_filter(['delete']),
           'description': 'Remove rows outside Usa, Australia, South Africa'}]
    res = refine('/command/core/apply-operations', {'project': SHARK, 'operations': json.dumps(op)}, csrf=True)
    if res.get('code') != 'ok':
        sys.exit('failed: %s' % res.get('message'))
    after = [r for _, r in shark_rows()]
    print('rows now:', len(after), '| kept rows identical:', after == keep_before)


if __name__ == '__main__':
    step = sys.argv[1] if len(sys.argv) > 1 else ''
    steps = {'build': build, 'apply': apply, 'verify': verify, 'delete': delete}
    if step not in steps:
        sys.exit(__doc__)
    steps[step]()
