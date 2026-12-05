#Lemons
Team member joined: Kaylee 

Team member joined: Catie, Jiya, and Leela also!



# The Relationship Between Weather Patterns and Shark Attacks

## Contributors

- Leela Harpalani
- Kaylee Cheu
- Catie Schultz
- Jiya Soni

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

<!-- Complete after final analysis. Summarize the integration process, major numerical findings, and conclusions. Expand the Summary section to 500-600 words. -->


## Data Profile

### Shark Attack Dataset

The shark attack dataset contains historical records of shark attacks around the world. It includes information such as the date of the attack, country, state, location, activity, injuries sustained, and whether the attack was fatal. Other available attributes include the age and gender of the individual and the species of shark involved.

The dataset is the primary source for our project because it provides the information needed to measure the frequency and severity of shark attacks. We narrowed the dataset to records from the United States, Australia, and South Africa from 1945 onward.

<!-- Add final record count, column descriptions, data source, file links, and data dictionary. -->

### Temperature Dataset

The second dataset is NOAA's Global Historical Climatology Network - Monthly (GHCN-M) dataset. It contains monthly average temperatures recorded at weather stations around the world.

The dataset includes station IDs, latitude, longitude, year, and monthly average temperatures in degrees Celsius. We filtered the data to include records from 1945 onward and stations within the three countries selected for our project.

This dataset allows us to compare temperature patterns with shark attack records using geographic location and time.

<!-- Add final dataset dimensions, file links, and documentation. -->

### Tropical Cyclone Dataset

The third dataset is NOAA's International Best Track Archive for Climate Stewardship (IBTrACS). It contains historical tropical cyclone records from around the world, including storm names, dates, ocean basins, latitude, longitude, wind speed, and storm intensity.

We filtered the dataset to include records from 1945 onward and observations associated with the main track of each storm. This dataset allows us to explore whether tropical cyclone activity and storm intensity are associated with changes in shark attack frequency or severity.

<!-- Add final record count, unique storm count, file links, and documentation. -->

### Data Integration

The three datasets are connected through geographic location and time. Because the datasets record location information differently, we used Wikidata city identifiers to help standardize geographic information.

<!-- Describe the final integration method, linkage keys, join types, temporal matching, integration results, and relevant scripts. -->

### Ethical and Legal Constraints

<!-- Discuss dataset licenses, redistribution permissions, personal information in shark attack records, and limitations associated with using historical observational data. -->


## Data Quality

### Accuracy

The shark attack dataset contains inconsistencies in location names, including typos and incorrectly entered locations. These inconsistencies make it difficult to automatically group attacks that occurred in the same geographic area.

We used Wikidata and additional online references to help identify and standardize locations. However, matching specific beaches or smaller towns to nearby cities introduces some geographic uncertainty.

The temperature and tropical cyclone datasets also rely on geographic coordinates that must be matched to nearby cities before integration.

### Completeness

The initial shark attack CSV contained 185 columns, 170 of which were completely empty. These unnecessary columns were identified during the data quality assessment.

The temperature dataset contains missing monthly temperature values for some weather stations and years. We decided to leave these values blank rather than introduce estimated temperatures.

The tropical cyclone dataset also contains missing values for storm names and wind speeds. These values were retained as missing rather than replaced with assumptions.

<!-- Add final missing-value statistics and explain how incomplete records were handled. -->

### Timeliness

All three datasets contain historical information, and our project focuses on records from 1945 onward. Because the datasets were collected over an extended period, the availability and completeness of records may differ across years.

<!-- Discuss dataset update frequencies, acquisition dates, temporal coverage, and differences between older and newer records. -->

### Consistency

One of the main consistency issues is that geographic locations are represented differently across the datasets. Shark attack records contain specific beaches, cities, and states, while the temperature and tropical cyclone datasets use geographic coordinates or weather station locations.

We also encountered differences in country codes within the temperature dataset, including SF for South Africa and AS for Australia. These differences required careful filtering and standardization.

Another inconsistency was the use of NA to represent the North Atlantic basin in the tropical cyclone dataset. Some software interpreted this value as missing data, which required an adjustment to the processing script.

<!-- Add final quality assessment results and links. Ensure the full Data Quality section is 500-1000 words. -->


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

<!-- Explain how the integrated dataset was analyzed, including grouping variables, calculations, and statistical methods. Link the analysis and visualization scripts. -->

### Shark Attack Trends Over Time

Our preliminary analysis of the shark attack dataset showed an increase in recorded attacks across the three selected countries between the 1990s and the 2000s. The number of recorded attacks increased from 45 in 1999 to 75 in 2000.

<!-- Verify these numbers using final data. Add final results and visualization. -->

### Relationship Between Temperature and Shark Attacks

<!-- Add numerical results, visualization, and interpretation. -->

### Relationship Between Tropical Cyclones and Shark Attacks

<!-- Add findings related to cyclone frequency and storm intensity, including numerical results and visualizations. -->

### Weather Patterns and Shark Attack Severity

<!-- Compare fatal and nonfatal attack proportions under different weather conditions, if supported by the integrated data. -->

### Interpretation of Results

<!-- Discuss the findings in relation to the research question. Distinguish correlation from causation. The full Findings section should be approximately 500 words. -->


## Future Work

### Lessons Learned

One of the main lessons from this project was the importance of standardizing data before attempting to integrate multiple datasets. Although all three datasets contain geographic and temporal information, differences in how these attributes are represented made the integration process more complex than we originally expected.

### Potential Future Improvements

Future work could expand the geographic scope beyond the United States, Australia, and South Africa. Including additional countries would provide a broader understanding of how shark attacks and weather patterns are related across different regions.

Another potential improvement would be to use more precise geographic matching methods that account for the distance between shark attack locations, weather stations, and tropical cyclone observations.

Additional variables, such as ocean temperatures, beach attendance, and human activity, could also provide more context when interpreting shark attack trends.

<!-- Expand this section to approximately 500-1000 words after final results are available. -->


## Challenges

### Large Datasets

One of our first challenges was that the temperature and tropical cyclone datasets were too large to conveniently upload to GitHub. We addressed this by filtering the datasets to include records from 1945 onward and reducing unnecessary observations while keeping the variables needed for our research question.

We also narrowed our geographic scope to three countries to make the cleaning and integration processes more manageable.

### Geographic Matching

Another major challenge was matching shark attack locations with the temperature and tropical cyclone datasets. Shark attack records often contain specific beaches or small towns that may not be available in Wikidata.

The tropical cyclone dataset presented an additional challenge because many of its coordinates are located in the ocean rather than near a specific city. Geographic matching therefore required additional processing to identify relevant locations.

For the temperature data, we reduced the dataset to one row per weather station before matching stations to cities, which made the matching process more efficient.

### Temporal Matching

The datasets do not all record time at the same level of detail. Shark attack and tropical cyclone records contain specific dates, while temperature data contains monthly averages. These differences required us to determine an appropriate temporal linkage method before integrating the datasets.

### Missing and Inconsistent Information

Some shark attack records contain missing location information, while temperature and tropical cyclone records contain missing weather measurements.

Rather than automatically filling in missing values, we needed to determine which records could reasonably be included in our analysis and acknowledge the limitations associated with incomplete data.

<!-- Add final challenges and solutions. Ensure this section is approximately 500 words. -->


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

<!-- Explain how to run the analysis and visualization scripts and locate the generated outputs. -->


## References

### Datasets

- Global Shark Attack File (GSAF).
- NOAA Global Historical Climatology Network - Monthly (GHCN-M).
- NOAA International Best Track Archive for Climate Stewardship (IBTrACS).

### Software and Tools

- Python
- pandas
- OpenRefine
- Wikidata
- GitHub

<!-- Add complete formatted citations, URLs, versions, and any additional software used. -->
