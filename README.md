# The Relationship Between Weather Patterns and Shark Attacks

## Contributors

- Leela Harpalani
- Kaylee Cheu
- Jiya Soni
- Catie Schultz

## Summary

### Project Overview and Motivation

The goal of our project is to understand the relationship between shark attacks and weather patterns. Specifically, we want to see if changes in temperature and tropical cyclone activity have any noticeable relationship with the number and severity of shark attacks.

To explore this relationship, we are using three datasets: historical shark attack records, NOAA's Global Historical Climatology Network - Monthly (GHCN-M) temperature data, and NOAA's International Best Track Archive for Climate Stewardship (IBTrACS) tropical cyclone data. These datasets provide information about historical shark attacks, monthly temperature averages, and tropical cyclone activity, respectively.

### Research Question

Do changes in weather patterns and storm severity have an effect on shark attacks?

### Project Scope

Originally, we planned to analyze shark attacks and weather patterns globally from 1945 onward. However, after reviewing the datasets, we realized that matching geographic locations across the entire world would take a significant amount of time due to differences in how location information is recorded.

We decided to narrow our project to the United States, Australia, and South Africa, which had the highest numbers of recorded shark attacks in our initial data assessment. Across all available years, these countries accounted for 2,593, 1,536, and 599 recorded attacks, respectively. When limiting the records to 1945 onward, there were 3,654 records remaining before further cleaning.

This change allowed us to focus more on data quality, cleaning, and integration while still exploring our original research question. However, our findings are limited to these three countries and should not be interpreted as representative of shark attacks globally.

### Summary of Findings

Our analysis included 3,523 recorded shark incidents across the United States, Australia, and South Africa between 1945 and 2024. We found a positive relationship between average monthly temperatures and shark incident frequency across all three countries, although temperature anomalies showed much weaker relationships. We also found that the average number of recorded incidents was higher during region-months with recorded tropical cyclone activity in both Australia and the United States.

The integration process successfully matched 3,457 of the 4,734 individual shark incident records with temperature measurements. Of the 3,399 records that could be checked for nearby storms, 365 had a qualifying storm match.

Although these findings suggest that weather patterns may be associated with shark incident frequency, other factors, such as seasonal differences in human activity and the amount of time people spend in the water, may also influence these patterns. Therefore, our results show associations between weather conditions and shark incidents rather than a direct causal relationship.

## Data Profile

### Shark Attack Dataset

The shark attack dataset, Global Shark Attack File incident log (GSAF5.xls), contains historical records of shark attacks around the world. The dataset is the primary source for our project because it provides the information needed to measure the frequency and severity of shark attacks. We narrowed the dataset to records from the United States, Australia, and South Africa from 1945 onward.

The final dataset has 4,728 records and 40 columns: 2,593 from the United States, 1,536 from Australia, and 599 from South Africa. Of these, 3,789 are dated 1945 or later. The file still keeps the older and undated records, so we filter by year when analyzing the 1945 onward period. The 40 columns are 16 from the original file, 9 added by matching each location to coordinates and a nearest city, and 15 added by joining the temperature and storm data. 

For shark attacks, the date, year, and time shows when the incident happened. The type shows the class of incidents as Unprovoked (3,547 records) or Provoked (443), with the incident location documented as country, state, location, and location with the state. The columns for activity, injury, and if the attack was fatal are also listed with 624 records marked as fatal. Details about the person's name, sex, and age, as well as the shark's species and size are also listed as individual columns. Geomatching was used to pinpoint each attack, so there are columns for the matched place, latitude, longitude, Geosource, and Geoconfidence for the match reliability. Based on Wikidata reconciliation, there is also the closest city or town to the attack location and its Wikidata identifier. 

After integration with the other two datasets, new columns were added like standardized date. From the temperature dataset, monthly temperature from the nearest station within 100 km, which was 3,454 records, were integrated. The integration added columns for temperature station ID, temperature station distance (km), month temperature (C), temperature anomaly (C), and temperature baseline years. The hurricane data, pulled from storms within 500 km and 7 days of the incident and found for 203 of 3,399 records checked, added columns for storm nearby, storm count, nearest storm ID, nearest storm name, storm distance (km), storm days from attack, storm wind (kt), and storm category.

### Integrated Shark Attack Dataset Dictionary

File: `shark_attacks_integrated.tsv` (4,728 rows, 40 columns, one row per incident)

#### Original incident fields

| Column | Type | Description |
|---|---|---|
| Date | Text | Incident date as written in the source |
| Year | Text | Year of incident; 0000 means unknown |
| Type | Category | Unprovoked, Provoked, Invalid, Watercraft, Sea Disaster, Questionable, and others |
| Country | Category | Usa, Australia, or South Africa |
| State | Text | State, province, or area |
| Location | Text | Place of the incident |
| Location + State | Text | Combined location from earlier cleaning |
| Activity | Text | What the person was doing |
| Name | Text | Person or vessel name (personal information) |
| Sex | Category | Mostly M or F |
| Age | Text | Mostly numbers, with some free text |
| Injury | Text | Description of injuries |
| Fatal Y/N | Category | Mostly Y or N, with some variants and UNKNOWN |
| Time | Text | Time of day, in several formats |
| Species | Text | Shark species or size |
| Source | Text | Who reported the incident |

#### Location fields

| Column | Type | Description |
|---|---|---|
| Geo Matched Place | Text | Place returned by OpenStreetMap Nominatim |
| Geo Latitude | Decimal degrees | Latitude of the matched place |
| Geo Longitude | Decimal degrees | Longitude of the matched place |
| Geo Source | Text | Geocoding service used |
| Geo Confidence | Category | high, medium, or low |
| Nearest City | Text | Closest city or town, from GeoNames |
| Distance to City (mi) | Number (miles) | Distance to that city |
| Nearest City Wikidata QID | Identifier | Wikidata ID of that city |
| City Match Flag | Category | ok, qid_fallback, no_qid, remote, or remote_small_town |

#### Date fields

| Column | Type | Description |
|---|---|---|
| Event Date | ISO 8601 date | YYYY-MM-DD, YYYY-MM, or YYYY, depending on what is known |
| Date Precision | Category | day, month, year, reported, or unknown; may add "(year conflict)" |

#### Temperature fields

| Column | Type | Description |
|---|---|---|
| Temp Station ID | Identifier | Nearest station within 100 km with data for that month |
| Temp Station Distance (km) | Number (km) | Distance to that station |
| Month Temp (C) | Number (°C) | Average air temperature for the incident month |
| Temp Anomaly (C) | Number (°C) | Difference from the station's average for that calendar month |
| Temp Baseline Years | Integer | Years in that average; an anomaly needs at least 10 |

#### Tropical cyclone fields

| Column | Type | Description |
|---|---|---|
| Storm Nearby | Y/N | Whether a storm was within 500 km and 7 days |
| Storm Count | Integer | Number of different storms in that window |
| Nearest Storm ID | Identifier | ID (SID) of the closest storm |
| Nearest Storm Name | Text | Name of that storm, if it has one |
| Storm Distance (km) | Number (km) | Distance to its closest track point |
| Storm Days From Attack | Integer (days) | Storm date minus attack date; negative means before the attack |
| Storm Wind (kt) | Number (knots) | Wind speed at that point, if recorded |
| Storm Category | Text | Intensity label, such as Tropical Storm or Cat 1 |

### Temperature Dataset

The second dataset is NOAA's Global Historical Climatology Network - Monthly (GHCN-M) dataset. It contains monthly average temperatures recorded at weather stations around the world. We filtered the data to include records from 1945 onward and stations within the three countries selected for our project. We used Version 4 (v4.0.1.20261010) of the quality-controlled, adjusted monthly mean temperature data, downloaded from [NOAA NCEI](https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-monthly) on October 11, 2026.

This dataset allows us to compare temperature patterns with shark attack records using geographic location and time. The final dataset has 558,396 rows and 17 columns, with one row per station per year, covering 13,288 stations from January 1945 to September 2026. United States stations supply 499,717 rows, Australian stations 51,280, and South African stations 7,399. About 9.0% of monthly values are missing. Because of its size, the final dataset (`ghcnm_final.csv`) and the raw NOAA file (`ghcnm.raw.gz`) are stored on [Box](https://uofi.box.com/s/mcu4so2eichb89l64kzj2dxijtbvcpko).

Within this dataset, there is a column for station ID, which begins with a code for one of the three countries, the station's latitude and longitude, the calendar year, and twelve months of average monthly temperature in degrees Celsius. Each station was also matched to its nearest city using city coordinates from Wikidata, and the full matching results, including each city's Wikidata identifier and distance from the station, are saved in [stations_cities.csv](data/proessed/stations_cities.csv). The GHCN-M data is produced by NOAA and is in the public domain, and the Wikidata city data is available under CC0.

### Temperature Input Dataset Dictionary

File: `ghcnm_final.csv` (558,396 rows, 17 columns, one row per station per year)

| Column | Type | Description |
|---|---|---|
| STATION_ID | Identifier | Station code; US = United States, AS = Australia, SF = South Africa |
| nearest_city | Text | Nearest Wikidata city, matched by distance; may be far away for remote stations |
| LAT | Decimal degrees | Station latitude |
| LON | Decimal degrees | Station longitude |
| YEAR | Integer | Calendar year |
| JAN to DEC | Number (°C) | Twelve columns of monthly average temperature |

File: `stations_cities.csv` (13,288 rows, one row per station)

| Column | Type | Description |
|---|---|---|
| STATION_ID | Identifier | Station code |
| LAT | Decimal degrees | Station latitude |
| LON | Decimal degrees | Station longitude |
| nearest_city | Text | Name of the nearest Wikidata city |
| city_qid | Identifier | Wikidata ID of that city |
| distance_km | Number (km) | Distance from the station to that city |

### Tropical Cyclone Dataset

The third dataset is NOAA's International Best Track Archive for Climate Stewardship (IBTrACS). It contains historical tropical cyclone records from around the world, including storm names, dates, ocean basins, latitude, longitude, wind speed, and storm intensity.

We filtered the dataset to include records from 1945 onward and observations associated with the main track of each storm. This dataset allows us to explore whether tropical cyclone activity and storm intensity are associated with changes in shark attack frequency or severity.

The final dataset has 45,157 track points and 11 columns, covering 3,938 unique storms from January 13, 1945 to January 2, 2026. Every point in our file is over land (distance to land is 0), so offshore storm positions are not included. There are also no points for January to April 2025. Wind speed is blank in 48.6% of rows and storm name in 35.7%.

The columns include the unique storm identification, storm season, date and time of the observation in ISO time, ocean basin code, latitude and longitude of the storm position, wind speed in knots, Saffir-Simpson intensity code and its label, and the distance of the storm to land in kilometers.

### Tropical Cyclone Input Dataset Dictionary

45,157 rows; one row per storm track point

| Column | Type | Description |
|---|---|---|
| SID | Identifier | Storm ID |
| SEASON | Integer | Storm season, not always the calendar year |
| NAME | Text | Storm name; often blank |
| ISO_TIME | ISO 8601 (UTC) | Time of the observation |
| BASIN | Code | Ocean basin: NA, EP, WP, NI, SI, SP, or SA |
| LAT | Decimal degrees | Storm latitude |
| LON | Decimal degrees | Storm longitude |
| USA_WIND | Number (knots) | Wind speed; often blank |
| USA_SSHS | Integer code | Saffir-Simpson intensity code |
| SSHS_LABEL | Text | Label for that code |
| DIST2LAND | Number (km) | Distance to land |

### Data Integration

The three datasets are connected through geographic location and time. Because the datasets record location information differently, we used Wikidata city identifiers to help standardize place names.

To prepare the shark data, we geocoded free text locations with OpenStreetMap's Nominatim service which gave coordinates for 4,533 of 4,728 records. Using GeoNames, we found the nearest city or town to each point and matched it to a Wikidata identifier in OpenRefine. We also converted the many date formates into a standard date and recorded whetehr it was exact to the day, month, or year.

The datasets don't share an ID, so we built keys from the place and time that were recorded in each dataset. For temperature, each attack is matched to the nearest station within 100 km that has a reading for the same month and year. For cyclones, each attack is matched to storm track points within 500 km and within 7 days of the attack date. Distances are great-circle distances that were calculated from the coordinates. The Wikidata identifiers describe the location but were not used as the join key.

We used left joins onto the shark data, so every attack record is kept and unmatched fields are left blank. Each attack gets at most one temperature station. Since several storms can fall within one window, we record the number of storms and the details of the closest one. 

Temperature was matched by month. We also calculated a temperature anomaly, which was the difference from that station's average for the same calendar month where at least 10 years of data exists. Storms are matched by day. A blank storm field means that it could not be checked, while "N" means that no storm was found. 

To analyze frequency, we also combined the data by country, state or province, year, and month. This table has 39,200 rows that represent 40 regions from January 1945 to August 2026, including months where there was no attack. 

Temperature was attached to 3,454 records which is 73.1% of all records. Storms could be checked for 3,399 records, and 203 had a storm nearby. The region-month table counts 3,606 shark attacks. 

Relevant scripts include get_gsaf.py to retrieve the shark attack file, shark_city_matching.py to geocode and identify nearest city and Wikidata identifier, and shark_weather_integration.py to join the three datasets and build the region-month table. 

### Ethical and Legal Constraints

The Global Shark Attack File's website domain has expired since beginning this project and downloading the updated dataset. We could not confirm its license or redistribution terms from the original source, and its availability did not mean that it was free to republish. For our analysis, we used a previously saved copy and archived versions on the Internet Archive will differ. The file can no longer be checked or updated at its original address, which limits reproducibility. For reproducibility, an outdated version of the file that was findable on the Internet Archive has been used as a substitute but does not include all of the data that is examined in our analysis. 

The temperature data comes from NOAA's GHCN-M Version 4, which is publicly available and in the public domain. The nearest city for each station was added using Wikidata, which is available under CC0. Some remote stations are far from their matched city, so the city label should be used as an approximate location. At least one station has physically impossible readings, so values should be checked before being used in other analyses.

The cyclone data, IBTrACS, is published by NOAA and is openly available. Our copy contains only over-land positions and is missing January to April 2025 so it should not be presented as the full archive. 

OpenStreetMap is under the Open Database License, which requires attribution and can required shared derived databases to use the same license. Wikidata is under public domain, and GeoNames requires attribution. 

Shark attack records include the names, ages, sex, injuries, and deaths of attack victims. Even when drawn from public reports, this is sensitive and some people involved could be minors or have living relatives. Names were not focused on in our analysis and the names could be removed before sharing the data for privacy concerns.  

Reporting has varied across time and countries, so some of the shark attacks in older or remote incidents may be underrepresented or include missing data. Attack counts also depend on population, tourism, and time spent in the water. Temperature is a monthly land-station average, not the water temperature at the time of the attack. Our results can show associations but not causes, and should not be used on their own to judge beach safety. 

## Data Quality

### Accuracy

The shark attack dataset contains inconsistencies in location names, including typos and incorrectly entered locations. These inconsistencies make it difficult to automatically group attacks that occurred in the same geographic area.

We used Wikidata and additional online references to help identify and standardize locations. However, matching specific beaches or smaller towns to nearby cities introduces some geographic uncertainty.

The temperature and tropical cyclone datasets also rely on geographic coordinates that must be matched to nearby cities before integration.

### Completeness

The initial shark attack CSV contained 185 columns, 170 of which were completely empty. These unnecessary columns were identified during the data quality assessment. We removed records outside the United States, Australia, and South Africa which reduced the data from 7,117 records to 4,728. Within these, Date and Year are always filled but some of the attributes about the attack including time, species of shark, and age of the person are missing. This did not have a large influence in our analysis because we did not focus on shark species or victim identification. 

The temperature dataset contains missing monthly temperature values for some weather stations and years. We decided to leave these values blank rather than introduce estimated temperatures. About 9% of the 6,700,752 monthly values are missing, and 69.9% of the station-years have all twelve months recorded. 

The tropical cyclone dataset also contains missing values for storm names and wind speeds. These values were retained as missing rather than replaced with assumptions. Wind speed is blank in 48.6% of the 45,157 rows, and the storm category is "Unknown" in 48.3% of the rows. The data also has no observations for January to April 2025.

We did not estimate or fill in any missing measurements. Records with incomplete information were kept in the shark dataset, and any weather field that could not be determined was left blank. Attacks without coordinates or a usable month could not be matched to temperature. Of the 3,536 records available to match temperature, 3,454 were matched. The region-month table leaves out 199 attacks since 1945 that lacked a month or a usable region. 

### Timeliness

All three datasets contain historical information, and our project focuses on records from 1945 onward. Because the datasets were collected over an extended period, the availability and completeness of records may differ across years.

The shark attack data has historical records from 1945-2026 with no clear update schedule because it depends on when a shark attack occurs and is recorded. The file was acquired on September 1, 2026. The temperature dataset has records from January 1945 to September 2026. It updates monthly and was acquired on October 11, 2026. Tropical cyclone data is recorded from January 13, 1945 to January 2, 2026 and updated at least twice a week. This data was acquired in September 2026. 

The number of temperature stations reporting rose from 4,318 in 1945 to 7,884 in 2000. Temperature matching was weaker for older attacks, so records from the 2020s had a higher match rate than from the 1940s. Recent records can also be incomplete. The shark data has 30 attacks in 2024, 46 in 2025, and 36 in 2026 compared with 70 or more a year from 2019 to 2023. The cyclone data has no observations for January to April 2025, and 2025 has much fewer observations than earlier years. 

### Consistency

One of the main consistency issues is that geographic locations are represented differently across the datasets. Shark attack records contain specific beaches, cities, and states, while the temperature and tropical cyclone datasets use geographic coordinates or weather station locations.

We also encountered differences in country codes within the temperature dataset, including SF for South Africa and AS for Australia. These differences required careful filtering and standardization.

Another inconsistency was the use of NA to represent the North Atlantic basin in the tropical cyclone dataset. Some software interpreted this value as missing data, which required an adjustment to the processing script.

The shark data was the least consistent since it came from free text. Australian states appear under 22 spellings, and 15 records had dates that disagreed with the year. We added standardized date and coordinate columns and left the original text unchanged. The state named in a record agreed with its coordinates in 98.9% of 4,435 comparable records. The cyclone data was highly consistent, with standard timestamps and no repeated storm and time pairs. The temperature data had no repeated station and year pairs. After integration, all 39,200 region-month keys were unique. 

## Data Cleaning

### Shark Attack Data

The shark attack dataset was cleaned using OpenRefine. Unnecessary columns were removed, and inconsistent or incorrectly entered geographic locations were corrected using Wikidata and additional references.

The dataset was narrowed to the United States, Australia, and South Africa. Specific beaches and smaller towns were matched to nearby or encompassing cities where appropriate to make integration with the other datasets more manageable.

<!-- Add final cleaning operations and links to scripts and OpenRefine history. -->

### Temperature Data

The temperature dataset was initially filtered to include records from 1945 onward and remove stations near the North and South Poles. It was then filtered to include only stations in the United States, Australia, and South Africa.

Each of the 13,288 weather stations identified during the interim stage was matched to its nearest city using geographic coordinates obtained from Wikidata. Haversine distance was used to determine the nearest city, and the city name and Wikidata identifier were matched back to the temperature records using the station ID.

Missing temperature values were left blank to avoid introducing estimated data.

<!-- Add final cleaning operations and links to scripts and OpenRefine history. -->

### Tropical Cyclone Data

The tropical cyclone dataset was filtered to include records from 1945 onward and observations associated with the main track of each storm. This reduced the size of the dataset while retaining relevant information about storm dates, locations, wind speeds, and intensity.

The processing script was updated to ensure that NA, which represents the North Atlantic basin, was not incorrectly interpreted as a missing value. Missing storm names and wind speed values were retained as null values.

<!-- Describe the final city matching process, geographic filters, cleaning operations, and relevant scripts. -->


## Findings

### Analysis Methodology

We conducted our analysis using the [regional monthly dataset](results/region_month_frequency.csv) and the [individual integrated shark attack dataset](results/shark_attacks_integrated.csv). The regional dataset connects the three original datasets using country, state or province, year, and month. We focused on 1945 through 2024 to maintain complete calendar years and avoid gaps in the more recent tropical cyclone data.

We used Python and pandas to calculate descriptive statistics, compare incident frequencies, and calculate Pearson correlation coefficients. We also used Matplotlib to visualize our results. The code used for these steps can be found in our [analysis script](scripts/analyze_weather.py) and [visualization script](scripts/visualize_weather.py).

The regional incident counts include all eligible incident classifications rather than only provoked and unprovoked attacks. Temperature measurements represent monthly air temperatures from land-based weather stations rather than ocean temperatures. Missing temperature and wind speed measurements were excluded from their respective correlation calculations.

### Shark Attack Trends

Our regional analysis included a total of 3,523 recorded shark incidents between 1945 and 2024. The United States had the highest number of recorded incidents with 2,115, followed by Australia with 932 and South Africa with 476.

![Shark incidents by country](results/visualizations/country_counts.png)

We also found differences in monthly incident patterns across the three countries. The United States recorded the most incidents in July, while Australia and South Africa recorded the most incidents in January. These patterns align with the summer months in their respective hemispheres, suggesting that seasonal weather conditions and increased human activity in the water may influence incident frequency.

![Monthly shark incident patterns](results/visualizations/monthly_counts.png)

### Relationship Between Temperature and Shark Attacks

We calculated correlations between average monthly temperatures and shark incident frequency for each country. All three countries showed positive correlations, indicating that higher average temperatures were generally associated with more recorded shark incidents.

However, the correlations between temperature anomalies and incident frequency were much weaker, ranging from approximately 0.016 to 0.037. This suggests that regular seasonal temperature patterns may be more closely associated with incident frequency than unusually warm or cold temperatures.

![Temperature correlations](results/visualizations/temperature_correlations.png)

### Relationship Between Tropical Cyclones and Shark Attacks

In both Australia and the United States, region-months with recorded tropical cyclone activity had higher average incident counts than those without recorded storms.

In Australia, the average increased from approximately 0.13 to 0.19 incidents per region-month. In the United States, the average increased from approximately 0.06 to 0.32 incidents per region-month. The difference was considerably larger in the United States.

South Africa was excluded from this visualization because there were too few region-months with recorded storm activity to make a meaningful comparison.

Although these findings suggest a relationship between storm activity and incident frequency, storms and shark incidents may both occur more frequently during particular seasons or in certain geographic regions.

![Storm activity and shark incidents](results/visualizations/storm_activity.png)

### Weather Patterns and Shark Attack Severity

Approximately 13.0% of recorded incidents in Australia, 12.8% in South Africa, and 4.3% in the United States were classified as fatal. These percentages use all recorded incidents as the denominator.

While the percentages differ across countries, these differences alone do not establish a relationship between weather conditions and attack severity. Other factors, such as the type of attack, shark species, location, and access to emergency medical care, could also influence the outcome.

![Fatal incident percentages](results/visualizations/fatality_percentage.png)

### Interpretation of Results

Overall, our analysis suggests that average temperature and tropical cyclone activity may be associated with shark incident frequency. However, these relationships do not establish that changes in weather directly cause an increase in shark attacks.

Of the 4,734 individual incident records, 4,536 had geographic coordinates and 3,457 were successfully matched with temperature data. Additionally, 365 of the 3,399 records checked for nearby storms had a qualifying match.

Although our integration process provided sufficient information to identify noticeable patterns, missing measurements, geographic uncertainty, limited storm coverage, and differences in human activity remain important limitations.

![Integration coverage](results/visualizations/integration_coverage.png)

Our complete [numerical results](results/analysis/) and [visualizations](results/visualizations/) are available in the repository.


## Future Work

### Lessons Learned

One of the main lessons from this project was the importance of standardizing data before attempting to integrate multiple datasets. Although all three datasets contain geographic and temporal information, differences in how these attributes are represented made the integration process more complex than we originally expected.

We also learned the importance of testing the entire workflow and checking the results at each stage. During our final workflow testing, we discovered that our integrated shark attack dataset contained significantly fewer records than intended. Correcting this issue changed our analysis results and allowed us to identify patterns that were not noticeable in the smaller dataset. This showed us how important it is to verify record counts, integration coverage, and intermediate results before drawing conclusions from the final analysis. 

Another lesson was to reduce data to the level needed for each step before processing it. For example, the temperature data has one row per station per year, but location matching only needs to happen once per station. Matching 13,288 unique stations instead of 558,396 rows made the process much faster. Looking up every row through Wikidata one at a time would have taken days and risked being blocked by the service.

Finally, we learned that online data sources can change or disappear. The Global Shark Attack File website became unavailable during our project, and Wikidata is edited continuously, so the same query may return different results in the future. Saving copies of the data we used, recording when it was downloaded, and storing checksums are necessary for others to reproduce our results.

### Potential Future Improvements

Future work could expand the geographic scope beyond the United States, Australia, and South Africa. Including additional countries would provide a broader understanding of how shark attacks and weather patterns are related across different regions.

Another potential improvement would be to use more precise geographic matching methods that account for the distance between shark attack locations, weather stations, and tropical cyclone observations. One option is to use the Wikidata identifiers already attached to both the shark attack and temperature data as a shared key. The shark data includes the Wikidata QID of each attack's nearest city, and the station-to-city lookup includes a QID for each temperature station, but these identifiers were used to describe locations rather than to join the datasets. Joining on the same city or administrative region identifier could make the integration more consistent and easier to check.

The temperature-to-city matching could also be improved. Some stations, especially on remote islands, were matched to cities hundreds of kilometers away. Setting a maximum distance or reviewing distant matches by hand would make the city labels more reliable. We also found at least one Wikidata entry with incorrect coordinates, which shows that the reference data should be checked as well.

A major improvement would be to replace land-based air temperature with sea surface temperature. Our temperature data comes from land weather stations, which may not reflect conditions in the water where shark attacks occur. Ocean temperature datasets, such as NOAA's sea surface temperature records, would likely be more relevant to shark behavior.

For the tropical cyclone data, future work should use the full IBTrACS archive instead of only over-land track points. Because our file only includes positions over land, storms offshore near popular beaches were not included, which may explain why so few attacks were matched to a nearby storm. Using the full track data would give a more complete picture of storm activity near the coast.

Additional variables, such as ocean temperatures, beach attendance, and human activity, could also provide more context when interpreting shark attack trends. Shark attack counts depend heavily on how many people are in the water. Adjusting attack counts for population, tourism, or beach visits would allow us to compare rates instead of raw counts, which would make comparisons across regions and years more meaningful.

Our analysis could also use methods designed for rare events. Most region-months have no shark attacks, so statistical models built for count data with many zeros, such as Poisson or negative binomial regression, may be more appropriate than simple correlations. We could also test whether weather affects shark activity after a delay, for example by comparing attacks with temperatures or storms from the previous month.

Finally, the workflow could include automated data quality checks. Checks for impossible temperature readings, missing coordinates, duplicate records, and low match rates could run each time the data is updated. This would make it easier to catch problems early and keep the results reliable as new data becomes available.

## Challenges

### Large Datasets

One of our first challenges was that the temperature and tropical cyclone datasets were too large to conveniently upload to GitHub. We addressed this by creating Python scripts that filtered the datasets to include records from 1945 onward and reduced unnecessary observations while keeping the variables needed for our research question.

We also narrowed our geographic scope to the United States, Australia, and South Africa to make the cleaning and integration processes more manageable. Although reducing the size of the tropical cyclone dataset made it easier to work with, it also limited the number of storm observations available for our analysis. This required us to consider the trade-off between maintaining a manageable dataset and preserving enough information to answer our research question.

### Geographic Matching

Another major challenge was matching shark attack locations with the temperature and tropical cyclone datasets. Shark attack records often contained specific beaches, small towns, or inconsistently spelled locations, while the other two datasets primarily used latitude and longitude.

To address this, we used OpenStreetMap, GeoNames, and Wikidata to identify geographic coordinates and standardize locations. The tropical cyclone dataset presented an additional challenge because many storm coordinates were located in the ocean rather than near a specific city.

For the temperature data, we reduced the dataset to one row per weather station before matching stations to their nearest cities using Haversine distance. We then matched the location information back to the original temperature records using the station ID. This made the process more efficient by avoiding repeated calculations for the same stations.

### Temporal Matching and Data Integration

The datasets did not all record time at the same level of detail. Shark attack and tropical cyclone records contained specific dates, while temperature data contained monthly averages. Some shark attack records also had incomplete or inconsistent dates.

We addressed this by standardizing dates and establishing specific criteria for matching records. Shark attacks were matched to temperature stations within 100 kilometers during the same month and to storm observations within 500 kilometers and seven days of the incident. We also created a regional dataset using country, state or province, year, and month as a composite key. This allowed us to compare weather conditions during months with and without recorded shark incidents.

### Missing and Inconsistent Information

All three datasets contained some missing or inconsistent information. Shark attack records were missing geographic details, temperature stations did not always have readings for every month, and many tropical cyclone observations lacked wind speed measurements.

We used OpenRefine and Python to standardize inconsistent values. Rather than estimating missing measurements, we retained them as missing and excluded them from calculations where necessary. Although this reduced the amount of usable data for certain parts of our analysis, it prevented us from introducing additional inaccuracies.

### Data Availability and Reproducibility

An unexpected challenge was that the original Global Shark Attack File website became unavailable during our project. This made it difficult to retrieve the same version of the dataset. We addressed this by retaining a previously downloaded copy and identifying an archived version, although the archived version does not contain all the same records.

We also organized our repository into separate folders and created individual scripts for data processing, integration, analysis, and visualization. By preserving our OpenRefine operation histories and documenting our workflow, we made it easier for others to understand and reproduce our work. However, differences between the available versions of the original shark attack dataset remain a limitation.


### Workflow Testing and Debugging

Another challenge we encountered was testing the automated workflow. During testing, we discovered a bug that caused the integrated shark attack dataset to contain significantly fewer records than intended. This affected our initial analysis and visualizations. We corrected the issue and reran the workflow, which allowed us to generate results using a much larger dataset.

We also experienced long processing times when performing Wikidata lookups through OpenRefine. To address this, we reused the existing Wikidata lookup datasets while preserving the original OpenRefine operation history. This made the workflow more efficient while maintaining documentation of how the data was originally obtained.

After regenerating the visualizations, we noticed that the original axis limits on the correlation graphs were cutting off some of the updated values. We adjusted the axis limits to range from -1 to 1, which represents the full range of possible Pearson correlation coefficients.

## Reproducing

### Repository Organization

<!-- Describe the final folder structure and file naming conventions. -->

### Software Dependencies

<!-- Link requirements.txt and explain how to install dependencies. -->

### Data Acquisition

<!-- Explain how to obtain the original datasets and verify their integrity using SHA-256 checks. Include links to acquisition scripts. -->

### Data Cleaning

<!-- Provide instructions for running cleaning scripts and applying OpenRefine history files. -->

### Data Integration

<!-- Explain how to execute the integration script and generate the integrated dataset. -->

### Workflow Execution

<!-- Provide exact commands for running both automated workflows and any required OpenRefine steps. -->

### Reproducing Analysis and Visualizations

After completing the data cleaning and integration steps, the analysis can be reproduced by running the following commands from the root directory of the repository:

```bash
python scripts/analyze_weather.py
python scripts/visualize_weather.py
```

The [analysis script](scripts/analyze_weather.py) reads the integrated regional and individual datasets and calculates descriptive statistics, temperature correlations, storm comparisons, fatality statistics, and integration coverage.

The numerical results are saved in the [results/analysis](results/analysis/) folder. The [visualization script](scripts/visualize_weather.py) uses these results to generate nine visualizations, which are saved in the [results/visualizations](results/visualizations/) folder.

The scripts require pandas, NumPy, and Matplotlib and are designed to run sequentially as part of the project's automated workflow.

## References

- The Global Shark Attack File was found at https://www.sharkattackfile.net/incidentlog.htm. Since the beginning of this project, the domain has expired and the original dataset is not active. The original dataset was downloaded and is available within the repo. The script pulls an outdated public version of the shark attack data.
- NEED TO INCLUDE BOTH LINKS

  
### Datasets

- Global Shark Attack File (GSAF).
- NOAA Global Historical Climatology Network - Monthly (GHCN-M), Version 4 (v4.0.1.20261010). NOAA National Centers for Environmental Information. https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-monthly. Accessed October 11, 2026.
- NOAA International Best Track Archive for Climate Stewardship (IBTrACS).

### Software and Tools

- Python
- pandas
- OpenRefine
- Wikidata
- GitHub
- NumPy
- scikit-learn

<!-- Add complete formatted citations, URLs, versions, and any additional software used. -->
