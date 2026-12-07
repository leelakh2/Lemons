"""Prepare the raw shark-attack file for the manual OpenRefine step.

Drops unused columns and blank rows, applies the Location fixes and title-cases Country.

Usage (from the repository root): python scripts/process_shark.py
Then import the output into OpenRefine (leave "Parse cell text into numbers" unticked) and apply
shark_manual_openrefine_ops.json from the Undo/Redo tab.
"""
import collections, csv, datetime, os, sys

RAW = os.path.join('data', 'raw', 'GSAF5.xls')
OUT = os.path.join('data', 'processed', 'Shark-Attack-Data-Processed.csv')

REMOVED_COLUMNS = set(
    ['pdf', 'href formula', 'Case Number', 'Case Number 2', 'original order', 'href']
    + [f"Column {i}" for a, b in [(22, 255)] for i in range(a, b + 1)])

# applied in order; each replaces an exact whole-cell value
LOCATION_EDITS = [{"St. Augustine, St. John's County": "St. Augustine, St. John's County",
  'St Augustine, St Johns County': "St. Augustine, St. John's County",
  'St. Augustine, St Johns County': "St. Augustine, St. John's County",
  'St Augustine, St. Johns County': "St. Augustine, St. John's County",
  'St. Augustine  St. Johns County': "St. Augustine, St. John's County",
  'St. Augustine, St. Johns County': "St. Augustine, St. John's County",
  'New Smyrna Beach, Volusia County': 'New Smyrna Beach, Volusia County',
  'New Smyrna Beach,  Volusia County': 'New Smyrna Beach, Volusia County',
  'New Smyrna  Beach, Volusia County': 'New Smyrna Beach, Volusia County',
  ' New Smyrna Beach, Volusia County': 'New Smyrna Beach, Volusia County',
  'New Smyrna Beach, Volusia County  ': 'New Smyrna Beach, Volusia County',
  'Daytona Beach, Volusia County': 'Daytona Beach, Volusia County',
  'Daytona Beach, Volusia County ': 'Daytona Beach, Volusia County',
  ' Daytona Beach, Volusia County': 'Daytona Beach, Volusia County',
  'Daytona  Beach, Volusia County': 'Daytona Beach, Volusia County',
  'Ponce de Leon Inlet, Volusia County ': 'Ponce de Leon Inlet, Volusia County ',
  'Ponce de Leon Inlet, Volusia County': 'Ponce de Leon Inlet, Volusia County ',
  'Ponce De Leon Inlet, Volusia County': 'Ponce de Leon Inlet, Volusia County ',
  'Ponce de Leon Inlet Volusia County': 'Ponce de Leon Inlet, Volusia County ',
  'St Augustine Beach, St Johns County': 'St Augustine Beach, St Johns County',
  'St Augustine Beach. St. Johns County': 'St Augustine Beach, St Johns County',
  "St. Augustine Beach, St. John's County": 'St Augustine Beach, St Johns County',
  'St. Augustine Beach, St. Johns County': 'St Augustine Beach, St Johns County',
  'Cocoa Beach, Brevard  County': 'Cocoa Beach, Brevard  County',
  'Cocoa Beach, Brevard County': 'Cocoa Beach, Brevard  County',
  ' Cocoa Beach, Brevard  County': 'Cocoa Beach, Brevard  County',
  'Cocoa  Beach, Brevard County': 'Cocoa Beach, Brevard  County',
  'Marathon, Monroe County': 'Marathon, Monroe County',
  ' Marathon, Monroe County': 'Marathon, Monroe County',
  'Marathon , Monroe County': 'Marathon, Monroe County',
  "Second Beach, Port St. John's": "Second Beach, Port St. John's",
  'Second Beach, Port St. Johns': "Second Beach, Port St. John's",
  'Second Beach, Port St Johns': "Second Beach, Port St. John's",
  'Fort Pierce, St. Lucie County': 'Fort Pierce, St. Lucie County',
  'Fort Pierce, St Lucie County': 'Fort Pierce, St. Lucie County',
  'Fort Pierce, St. Lucie County ': 'Fort Pierce, St. Lucie County',
  "Jeffrey's Bay": "Jeffrey's Bay",
  'Jeffreys Bay': "Jeffrey's Bay",
  'Jeffrey’s Bay': "Jeffrey's Bay",
  'Ponce Inlet, New Smyrna Beach, Volusia County': 'Ponce Inlet, New Smyrna Beach, Volusia County',
  'New Smyrna Beach / Ponce Inlet, Volusia County': 'Ponce Inlet, New Smyrna Beach, Volusia County',
  'Ponce Inlet,  New Smyrna Beach, Volusia County': 'Ponce Inlet, New Smyrna Beach, Volusia County',
  'Crescent Beach, St. Johns County': 'Crescent Beach, St. Johns County',
  'Crescent Beach St. Johns County': 'Crescent Beach, St. Johns County',
  'Crescent Beach, St Johns County': 'Crescent Beach, St. Johns County',
  'Daytona Beach Shores, Volusia County': 'Daytona Beach Shores, Volusia County',
  'Daytona Beach Shores Volusia County': 'Daytona Beach Shores, Volusia County',
  'Daytona Beach Shores,  Volusia County': 'Daytona Beach Shores, Volusia County',
  'Cheynes Beach': 'Cheynes Beach',
  'Cheynes Beach ': 'Cheynes Beach',
  'Cheynes beach ': 'Cheynes Beach',
  'Isle of Palms, Charleston County': 'Isle of Palms, Charleston County',
  'Isle of Palms,  Charleston County': 'Isle of Palms, Charleston County',
  'Isle of Palms, Charleston County ': 'Isle of Palms, Charleston County',
  'Millers Point': 'Millers Point',
  "Miller's Point": 'Millers Point',
  'Miller’s Point': 'Millers Point',
  'Thursday Island': 'Thursday Island',
  ' Thursday Island': 'Thursday Island',
  'Thursday Island?': 'Thursday Island',
  "Sunset Beach, O'ahu": "Sunset Beach, O'ahu",
  'Sunset Beach, Oahu': "Sunset Beach, O'ahu",
  'Jupiter, Palm Beach County': 'Jupiter, Palm Beach County',
  'Jupiter Beach, Palm Beach County': 'Jupiter, Palm Beach County',
  'Haleiwa, Oahu': "Hale'iwa, Oahu",
  "Hale'iwa, O'ahu": "Hale'iwa, Oahu",
  'Daedalus Reef': 'Daedalus Reef',
  'Daedalus Reef\xa0': 'Daedalus Reef',
  'Ouvéa': 'Ouvéa',
  'Ouvea': 'Ouvéa',
  'Pawleys Island, Georgetown County': 'Pawleys Island, Georgetown County',
  'Pawley’s Island, Georgetown County': 'Pawleys Island, Georgetown County',
  '300 miles East of Easter Island': '300 miles East of Easter Island',
  '300 miles east of Easter Island': '300 miles East of Easter Island',
  'North Steyne': 'North Steyne',
  'North Steyne ': 'North Steyne',
  'Khor Fakkan': 'Khor Fakkan',
  'Khor Fakkan ': 'Khor Fakkan',
  "Miller's Point, False Bay": "Miller's Point, False Bay",
  'Millers Point, False Bay': "Miller's Point, False Bay",
  'Kidd’s Beach': 'Kidd’s Beach',
  "Kidd's Beach": 'Kidd’s Beach',
  'Piedade': 'Piedade',
  'Piedade ': 'Piedade',
  'Pismo Beach, San Luis Obispo County': 'Pismo Beach, San Luis Obispo County',
  'Pismo Beach, San Luis  Obispo County': 'Pismo Beach, San Luis Obispo County',
  'Kahului, Maui': 'Kahului, Maui',
  ' Kahului, Maui': 'Kahului, Maui',
  'Guardalavaca Beach': 'Guardalavaca Beach',
  'Guardalavaca Beach ': 'Guardalavaca Beach',
  'Makemo Atoll': 'Makemo Atoll',
  'Makemo atoll,': 'Makemo Atoll',
  'Jupiter Inlet off Jupiter Beach Palm Beach County': 'Jupiter Inlet off Jupiter Beach Palm Beach County',
  'Off Jupiter Inlet, Palm Beach County': 'Jupiter Inlet off Jupiter Beach Palm Beach County',
  'Florida Keys': 'Florida Keys',
  'Florida Keys ': 'Florida Keys',
  'Daytona, Volusia County': 'Daytona, Volusia County',
  'Daytona, Volusia County ': 'Daytona, Volusia County',
  "Port St. John's": "Port St. John's",
  'Port St. Johns': "Port St. John's",
  'Woy Woy  on the Brisbane Waters': 'Woy Woy  on the Brisbane Waters',
  'Woy Woy on the Brisbane Waters': 'Woy Woy  on the Brisbane Waters',
  "Kekaha Beach, Kaua'i": "Kekaha Beach, Kaua'i",
  'Kekaha Beach, Kauai': "Kekaha Beach, Kaua'i",
  'Brothers Island': 'Brothers Island',
  "Brothers' Island": 'Brothers Island',
  'Stuart Beach, Martin County': 'Stuart Beach, Martin County',
  'Stuart Beach, Martin County ': 'Stuart Beach, Martin County',
  'Shatt-al-Arab River': 'Shatt-al-Arab River',
  'Shatt-al-Arab River ': 'Shatt-al-Arab River',
  'Pic du Diable': 'Pic du Diable',
  'Pic du Diable ': 'Pic du Diable',
  ' Perth': ' Perth',
  'Perth': ' Perth',
  "Barber’s Point, O'ahu": "Barber’s Point, O'ahu",
  "Barbers Point, O'ahu": "Barber’s Point, O'ahu",
  'Kings Beach, Caloundra': 'Kings Beach, Caloundra',
  'King’s Beach, Caloundra': 'Kings Beach, Caloundra',
  'Off Fort Pierce, St Lucie County': 'Off Fort Pierce, St Lucie County',
  'Off Fort Pierce, St. Lucie County': 'Off Fort Pierce, St Lucie County',
  'Lori Wilson Park, Cocoa Beach, Brevard  County': 'Lori Wilson Park, Cocoa Beach, Brevard  County',
  'Lori Wilson Park, Cocoa Beach, Brevard County': 'Lori Wilson Park, Cocoa Beach, Brevard  County',
  "Makaha, O'ahu": "Makaha, O'ahu",
  'Makaha, Oahu': "Makaha, O'ahu",
  'Port Elizabeth': 'Port Elizabeth',
  'Port Elizabeth ': 'Port Elizabeth',
  'Lauderdale-by-the-Sea, Broward County': 'Lauderdale-by-the-Sea, Broward County',
  'Lauderdale-By-The-Sea, Broward County': 'Lauderdale-by-the-Sea, Broward County',
  'Jervis Bay': 'Jervis Bay',
  'Jervis Bay ': 'Jervis Bay',
  'Ocean Grove  Beach': 'Ocean Grove  Beach',
  'Ocean Grove Beach': 'Ocean Grove  Beach',
  "O'ahu": "O'ahu",
  'Oahu': "O'ahu",
  "Fisherman's Island, near Port Moresby": "Fisherman's Island, near Port Moresby",
  'Fisherman’s Island near Port Moresby': "Fisherman's Island, near Port Moresby",
  'Glenelg': 'Glenelg',
  'Glenelg ': 'Glenelg',
  'Huntington Beach, Orange County': 'Huntington Beach, Orange County',
  ' Huntington Beach, Orange County': 'Huntington Beach, Orange County',
  'Finschafen': 'Finschafen',
  'Finschafen  ': 'Finschafen',
  'Suva Harbor': 'Suva Harbor, Suva',
  'Suva Harbor, Suva': 'Suva Harbor, Suva',
  'Palm Beach': 'Palm Beach',
  'Palm Beach?': 'Palm Beach',
  "Lambert's Beach, Mackay": "Lambert's Beach, Mackay",
  'Lambert’s Beach, Mackay': "Lambert's Beach, Mackay",
  'Newcastle': 'Newcastle',
  'Newcastle ': 'Newcastle',
  'Atchin Island off Malakula': 'Atchin Island off Malakula',
  'Atchin Island, off Malakula': 'Atchin Island off Malakula',
  '"Stuart Rocks", Martin County': '"Stuart Rocks", Martin County',
  'Stuart Rocks, Martin County': '"Stuart Rocks", Martin County',
  'Brisbane': 'Brisbane',
  'Brisbane ': 'Brisbane',
  'Bar Beach, Newcastle': 'Bar Beach, Newcastle',
  'Bar Beach, Newcastle ': 'Bar Beach, Newcastle',
  'Kei River Mouth': 'Kei River Mouth',
  'Kei River mouth': 'Kei River Mouth',
  'Satellite Beach, Brevard County': 'Satellite Beach, Brevard County',
  'Satellite  Beach, Brevard County': 'Satellite Beach, Brevard County',
  'Hanalei Bay, Kauai': 'Hanalei Bay, Kauai',
  'Hanalei Bay, Kauai, ': 'Hanalei Bay, Kauai',
  'Smyrna Dunes  Park, New Smyrna Beach, Volusia County': 'Smyrna Dunes  Park, New Smyrna Beach, Volusia County',
  'Smyrna Dunes Park, New Smyrna Beach, Volusia County': 'Smyrna Dunes  Park, New Smyrna Beach, Volusia County',
  'Byron Bay': 'Byron Bay',
  'Byron Bay ': 'Byron Bay',
  'Boa Viagem Beach, Recife': 'Boa Viagem Beach, Recife',
  ' Boa Viagem Beach, Recife': 'Boa Viagem Beach, Recife',
  'Waveland Beach, Hutchinson Island, St Lucie County': 'Waveland Beach, Hutchinson Island, St Lucie County',
  'Waveland Beach, Hutchinson Island, St. Lucie County': 'Waveland Beach, Hutchinson Island, St Lucie County',
  'Coogee': 'Coogee',
  'Coogee ': 'Coogee',
  'South Coast': 'South Coast',
  'South coast': 'South Coast',
  'Hobe Sound, Palm Beach County': 'Hobe Sound, Palm Beach County',
  'Hobe Sound Beach, Palm Beach County': 'Hobe Sound, Palm Beach County',
  'Salt Rock ': 'Salt Rock ',
  'Salt Rock': 'Salt Rock ',
  'Buffels Bay (near Knysna)': 'Buffels Bay (near Knysna)',
  'Buffels Bay near Knysna': 'Buffels Bay (near Knysna)',
  'Riviera Beach, Palm Beach County': 'Riviera Beach, Palm Beach County',
  ' Riviera Beach, Palm Beach County': 'Riviera Beach, Palm Beach County',
  'Holden Beach, Brunswick County': 'Holden Beach, Brunswick County',
  'Holden Beach. Brunswick County': 'Holden Beach, Brunswick County',
  'Melbourne Beach, Brevard County': 'Melbourne Beach, Brevard County',
  'Melbourne Beach, Brevard County ': 'Melbourne Beach, Brevard County',
  ' Botany Bay ': ' Botany Bay ',
  'Botany Bay?': ' Botany Bay ',
  'Ponte Vedra Beach, St Johns County': 'Ponte Vedra Beach, St Johns County',
  'Ponte Vedra Beach, St. Johns County': 'Ponte Vedra Beach, St Johns County',
  'Jensen Beach, Martin County': 'Jensen Beach, Martin County',
  'Jensen Beach, Martin County ': 'Jensen Beach, Martin County',
  "Nobby's Beach": "Nobby's Beach",
  'Nobbys Beach': "Nobby's Beach",
  'Dunedin': 'Dunedin',
  'Dunedin ': 'Dunedin',
  'Fort Pierce Inlet, St Lucie County': 'Fort Pierce Inlet, St Lucie County',
  'Fort Pierce Inlet, St. Lucie County': 'Fort Pierce Inlet, St Lucie County',
  'Matagorda Beach': 'Matagorda Beach',
  'Matagorda Beach Matagorda': 'Matagorda Beach',
  'Great Barrier Reef': 'Great Barrier Reef',
  'Great Barrier Reef  ': 'Great Barrier Reef',
  'Durban': 'Durban',
  'Durban ': 'Durban',
  "Simon's Bay": "Simon's Bay",
  'Simon’s Bay': "Simon's Bay",
  'St. Lucie County': 'St. Lucie County',
  'St Lucie County': 'St. Lucie County',
  'Bondi': 'Bondi',
  'Bondi ': 'Bondi',
  'Waikiki': 'Waikiki',
  'Waikiki, ': 'Waikiki',
  'Georges River': 'Georges River',
  'George’s River': 'Georges River',
  'Fort Pierce Inlet State Park, St Lucie County': 'Fort Pierce Inlet State Park, St Lucie County',
  'Fort Pierce Inlet State Park, St. Lucie County': 'Fort Pierce Inlet State Park, St Lucie County',
  'Key West, Monroe County': 'Key West, Monroe County',
  'Key West, Monroe County ': 'Key West, Monroe County',
  'Cancun': 'Cancun',
  'Cancún': 'Cancun',
  'Near Sydney': 'Near Sydney',
  'Near Sydney ': 'Near Sydney',
  'Volusia County': 'Volusia County',
  'Volusia County  ': 'Volusia County',
  'North Topsail Beach, Onslow County': 'North Topsail Beach, Onslow County',
  'North Topsail Beach, Onslow  County': 'North Topsail Beach, Onslow County',
  'Alligator Reef off Islamorada, Monroe County': 'Alligator Reef off Islamorada, Monroe County',
  'Alligator Reef, off Islamorada, Monroe County': 'Alligator Reef off Islamorada, Monroe County',
  'Atlantic Beach, Carteret  County': 'Atlantic Beach, Carteret  County',
  'Atlantic Beach, Carteret County': 'Atlantic Beach, Carteret  County'},
 {'Petite-Ile': 'Petite-Ile', 'Petite-île': 'Petite-Ile'},
 {'Latigo Point / Paradise Cove, west of Malibu, Los Angeles County': 'Latigo Point / Paradise Cove, west of '
                                                                      'Malibu, Los Angeles County',
  'Latigo Point / Paradise Cove,west of Malibu, Los Angeles County': 'Latigo Point / Paradise Cove, west of '
                                                                     'Malibu, Los Angeles County',
  'Shatt-al-Arab River': 'Shatt-al-Arab River',
  'Shatt-al Arab River': 'Shatt-al-Arab River',
  'Vera Cruz': 'Vera Cruz',
  'Veracruz': 'Vera Cruz',
  'Boucan Canot': 'Boucan Canot',
  'Boucan-Canot': 'Boucan Canot',
  'Simons Town': 'Simons Town',
  'Simonstown': 'Simons Town',
  'Sharm el-Sheikh ': 'Sharm el-Sheikh ',
  'Sharm-el-Sheikh': 'Sharm el-Sheikh ',
  'Palm Beach County': 'Palm Beach County',
  ' Palm Beach County': 'Palm Beach County',
  'Western Port Bay': 'Western Port Bay',
  'Westernport Bay': 'Western Port Bay',
  'Key Biscayne, Miami, Dade County': 'Key Biscayne, Miami, Dade County',
  'Key Biscayne, Miami-Dade County': 'Key Biscayne, Miami, Dade County',
  'La Jolla, San Diego County': 'La Jolla, San Diego County',
  'LaJolla, San Diego County': 'La Jolla, San Diego County',
  'Ormond By The Sea, Volusia County': 'Ormond By The Sea, Volusia County',
  'Ormond-by-the-Sea, Volusia County': 'Ormond By The Sea, Volusia County',
  'Chateau Royal Beach, Noumea': 'Chateau Royal Beach, Noumea',
  'Château-Royal Beach , Noumea': 'Chateau Royal Beach, Noumea',
  'Sea Bright, Monmouth County': 'Sea Bright, Monmouth County',
  'Seabright, Monmouth County': 'Sea Bright, Monmouth County',
  'Cape Kiwanda, Tillamook County': 'Cape Kiwanda, Tillamook County',
  'Cape Kiwanda,Tillamook County': 'Cape Kiwanda, Tillamook County',
  'Coral Bay, Sharm el-Sheikh': 'Coral Bay, Sharm el-Sheikh',
  'Coral Bay, Sharm-el-Sheikh': 'Coral Bay, Sharm el-Sheikh',
  'La Lucia': 'La Lucia',
  'LaLucia': 'La Lucia',
  'Roches Noire': 'Roches Noire',
  'Roches Noires': 'Roches Noire'},
 {'Parramatta River': 'Parramatta River',
  'Parramata River': 'Parramatta River',
  'Paramatta River': 'Parramatta River',
  'Stil Bay': 'Stil Bay',
  'Stilbaai': 'Stil Bay',
  'Still Bay': 'Stil Bay',
  'Hooghly River': 'Hooghly River',
  'Hoogly River': 'Hooghly River',
  'Kralievica': 'Kralievica',
  'Kraljevica': 'Kralievica',
  'Scottburgh': 'Scottburgh',
  'Scotburgh': 'Scottburgh',
  'Crowdy Baay': 'Crowdy Bay',
  'Crowdy Bay': 'Crowdy Bay',
  'Struis Bay': 'Struis Bay',
  'Struisbaai': 'Struis Bay'},
 {'Lamassa Island, 16 miles from Lambom Island': 'Lamassa Island, 16 miles from Lambom Island',
  'Lamassa Island, 16 miles from Lambon Island': 'Lamassa Island, 16 miles from Lambom Island',
  'Pointe au Sal': 'Pointe au Sal',
  'Pointe au Sel': 'Pointe au Sal',
  'Ponta do Ouro': 'Ponta do Ouro',
  'Ponto do Ouro': 'Ponta do Ouro',
  'Bethune Beach, Volusia County': 'Bethune Beach, Volusia County',
  'Behune Beach, Volusia County': 'Bethune Beach, Volusia County',
  'Fremantle': 'Fremantle',
  'Freemantle': 'Fremantle',
  'Sugarloaf Bay, Middle Harbor, Sydney': 'Sugarloaf Bay, Middle Harbor, Sydney',
  'Sugarloaf Bay, Middle Harbour, Sydney': 'Sugarloaf Bay, Middle Harbor, Sydney',
  'Nort stated': 'Not stated',
  'Not stated': 'Not stated',
  'Bribie Island': 'Bribie Island',
  'Brible Island': 'Bribie Island',
  'Atlantic Beach, Duval County': 'Atlantic Beach, Duval County',
  'Atlantiic Beach, Duval County': 'Atlantic Beach, Duval County',
  "Brenecke Beach, Po'ipu, Kaua'i": "Brenecke Beach, Po'ipu, Kaua'i",
  "Brennecke Beach, Po'ipu, Kaua'i": "Brenecke Beach, Po'ipu, Kaua'i",
  'Florida Straits': 'Florida Straits',
  'Florida Strait': 'Florida Straits',
  'Clarkes Beach, Byron Bay': 'Clarkes Beach, Byron Bay',
  'Clarks Beach, Byron Bay': 'Clarkes Beach, Byron Bay',
  'San Miguel Island, Santa Barbara County': 'San Miguel Island, Santa Barbara County',
  'San Miguel Islandl, Santa Barbara County': 'San Miguel Island, Santa Barbara County',
  'Jacksonville, Duval County': 'Jacksonville, Duval County',
  'Jacksonvlle, Duval County': 'Jacksonville, Duval County',
  'St. Petersburg, Pinellas County': 'St. Petersburg, Pinellas County',
  'St. Petersburg, Pinnellas County': 'St. Petersburg, Pinellas County',
  'Sydney Harbor': 'Sydney Harbor',
  'Sydney Harbour': 'Sydney Harbor',
  'Ntlonyana Bay': 'Ntlonyana Bay',
  'Ntlonyane Bay': 'Ntlonyana Bay',
  'Indialantic, Brevard County': 'Indialantic, Brevard County',
  'Indiatlantic, Brevard County': 'Indialantic, Brevard County',
  'Apia Harbor': 'Apia Harbor',
  'Apia Harbour': 'Apia Harbor',
  'Monterey, Monterey County': 'Monterey, Monterey County',
  'Monterey, Montery County': 'Monterey, Monterey County',
  'Chatham Island': 'Chatham Island',
  'Chatham Islands': 'Chatham Island'},
 {'Miami, Miami-Dade County': 'Miami, Miami-Dade County', 'Miami, Miami-Date County': 'Miami, Miami-Dade County'}]


def openrefine_headers(raw):
    """Name columns the way OpenRefine's importer does: blank -> 'Column N', repeats -> 'Name 2', 'Name 3'."""
    names, seen = [], collections.Counter()
    for i, h in enumerate(raw):
        h = '' if h is None else str(h).strip()
        h = h or f'Column {i + 1}'
        seen[h] += 1
        names.append(h if seen[h] == 1 else f'{h} {seen[h]}')
    return names


def cell_text(v):
    """Excel values as OpenRefine would show them: 2024.0 -> '2024', dates -> ISO, blanks -> ''."""
    if v is None:
        return ''
    if isinstance(v, float):
        if v != v:                                   # NaN
            return ''
        return str(int(v)) if v.is_integer() else repr(v)
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.isoformat()
    return str(v)


def read_rows(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in ('.csv', '.tsv', '.txt'):
        with open(path, newline='', encoding='utf-8-sig') as f:
            yield from csv.reader(f, delimiter='\t' if ext == '.tsv' else ',')
        return
    import pandas as pd
    df = pd.read_excel(
        path,
        header=None,
        dtype=object,
        keep_default_na=False,
        engine='xlrd' if ext == '.xls' else None
    )
    for row in df.itertuples(index=False):
        yield [cell_text(v) for v in row]


def title_case(s):
    """OpenRefine toTitlecase (WordUtils.capitalizeFully): lower-case, then capitalise after whitespace only."""
    out, cap = [], True
    for ch in s.lower():
        out.append(ch.upper() if cap else ch)
        cap = ch.isspace()
    return ''.join(out)


rows = read_rows(RAW)
header = openrefine_headers(next(rows))
keep = [i for i, h in enumerate(header) if h not in REMOVED_COLUMNS]
names = [header[i] for i in keep]
for col in ('Country', 'Location'):
    if col not in names:
        sys.exit(f'column {col!r} not found; columns are: {names}')
ci, li = names.index('Country'), names.index('Location')

os.makedirs(os.path.dirname(OUT), exist_ok=True)
written = 0
with open(OUT, 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(names)
    for raw in rows:
        r = [raw[i] if i < len(raw) else '' for i in keep]
        if not any(v.strip() for v in r):
            continue
        for edit in LOCATION_EDITS:
            r[li] = edit.get(r[li], r[li])
        r[ci] = title_case(r[ci])
        w.writerow(r)
        written += 1

print(f'{len(header)} columns in -> {len(names)} kept; {written} rows -> {OUT}')