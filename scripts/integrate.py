#!/usr/bin/env python3
"""Integrate shark-attack, hurricane-track and monthly temperature data by location and date.

Research question: are changes in weather (storms, temperature) related to changes in shark attack frequency?

Run from the repository root (Snakemake does this for you):
    snakemake -s Snakefile_analyze --cores 1
or directly:
    python3 scripts/integrate.py

Inputs (CSV files exported from OpenRefine after applying the saved histories in openrefine/)
  data/cleaned/Shark-Attack-Data-Cleaned.csv    Shark Attack Data, already carrying `Geo Latitude`/`Geo Longitude` columns
  data/cleaned/hurricane-data-cleaned.csv  storm track points: SID, SEASON, NAME, ISO_TIME, BASIN, LAT, LON, USA_WIND, USA_SSHS,
                            SSHS_LABEL, DIST2LAND
  data/cleaned/temp-data-cleaned.csv     GHCN-monthly style, one row per station-year: STATION_ID, nearest_city, LAT, LON, YEAR,
                            JAN..DEC (deg C)
  data/places/places_qid.tsv and data/places/tier2/places_qid.tsv
                            GeoNames populated places with admin1 codes; used only to say which state/province a
                            station or storm point is in

Outputs (results/)
  shark_attacks_integrated.csv   the shark rows for the three countries plus the new weather columns
  region_month_frequency.csv     one row per state/province per month
  summary.json                   counts describing what was matched

Scope: only rows whose Country is Usa, Australia or South Africa are integrated and written. All other rows
(including rows with a blank Country, American Samoa and Us Virgin Islands) are dropped from the output.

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
  * The storm file keeps only points with DIST2LAND <= 500 km (set during OpenRefine cleaning, matching
    STORM_MAX_KM). Storm points farther offshore are not in the data, but they could not match an attack anyway.
  * Temperatures are monthly air temperatures at land stations, not daily values or sea temperatures.
  * Attack counts also change with population, beach use and reporting. Correlation is not causation.
  * STORM_GAPS and the "end of storm file" check depend on the IBTrACS file that was downloaded. If you
    download a newer version, re-check them.
"""
import collections, csv, datetime as dt, json, math, os, re, sys

SHARK_CSV = os.path.join('data', 'cleaned', 'Shark-Attack-Data-Cleaned.csv')
HURR_CSV = os.path.join('data', 'cleaned', 'hurricane-data-cleaned.csv')
TEMP_CSV = os.path.join('data', 'cleaned', 'temp-data-cleaned.csv')
PLACES_DIR = os.path.join('data', 'places')
OUT = 'results'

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



# ------------------------------------------------------------ reading the OpenRefine exports
def read_csv(path):
    """All rows of a CSV as dicts of text ('' for missing cells)."""
    if not os.path.exists(path):
        sys.exit(f'missing input file: {path}\nExport it from OpenRefine first (see openrefine/README.md).')
    with open(path, newline='', encoding='utf-8-sig') as f:
        return [{k: (v or '') for k, v in r.items() if k is not None} for r in csv.DictReader(f)]


def shark_rows():
    """[(row_index, {column: text})]; the index is the row's position in the file."""
    return list(enumerate(read_csv(SHARK_CSV)))


def table(path):
    """Rows of a CSV, skipping completely empty rows."""
    return [r for r in read_csv(path) if any(v.strip() for v in r.values())]


def check_inputs():
    """Fail early, with a readable message, if an export is missing columns or has the wrong shape."""
    required = {
        SHARK_CSV: ['Country', 'Date', 'Year', 'State', 'Type', 'Fatal Y/N', 'Geo Latitude', 'Geo Longitude'],
        HURR_CSV: ['SID', 'NAME', 'ISO_TIME', 'LAT', 'LON', 'USA_WIND', 'SSHS_LABEL'],
        TEMP_CSV: ['STATION_ID', 'LAT', 'LON', 'YEAR'] + [m.upper() for m in MONTHS],
    }
    for path, cols in required.items():
        if not os.path.exists(path):
            sys.exit(f'missing input file: {path}\nExport it from OpenRefine first (see openrefine/README.md).')
        with open(path, newline='', encoding='utf-8-sig') as f:
            have = next(csv.reader(f), [])
        missing = [c for c in cols if c not in have]
        if missing:
            sys.exit(f'{path}: missing columns {missing}. Check that the right OpenRefine history was applied '
                     f'and that the export is a comma-separated CSV.')
        if path == SHARK_CSV:
            clash = [c for c in NEW_COLUMNS if c in have]
            if clash:
                sys.exit(f'{path}: these columns are created by this script but already exist: {clash}. '
                         f'Remove the integration steps from the OpenRefine history.')
    first = table(HURR_CSV)[:1]
    try:
        if first:
            float(first[0]['LAT'])
    except ValueError:
        sys.exit(f'{HURR_CSV}: LAT of the first data row is not a number. The IBTrACS units row (the second '
                 f'header row) must be removed before or during cleaning.')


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
    check_inputs()
    print('reading cleaned files ...', flush=True)
    sharks, hurr, temp = shark_rows(), table(HURR_CSV), table(TEMP_CSV)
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
    print(f'storms: {len(hurr):,} points, {len({r["SID"] for r in hurr}):,} storms, through {storm_end}')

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

    integrated = [{**r, **matches[i]} for i, r in sharks if i in matches]
    with open(os.path.join(OUT, 'shark_attacks_integrated.csv'), 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(integrated[0]))
        w.writeheader()
        w.writerows(integrated)
    print(f'wrote {len(integrated):,} integrated shark rows -> {OUT}/shark_attacks_integrated.csv')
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




if __name__ == '__main__':
    build()
