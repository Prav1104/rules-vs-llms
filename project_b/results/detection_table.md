Data: nyc311_2023.csv (REAL), 10 batches x 2000 rows, injection rate 0.02

| Problem | Family | Batch detection | Row recall | False-alarm batches | False-alarm rows | Raw-data alert rows | Rows/s | $ / 1M rows | Example alert |
|---|---|---|---|---|---|---|---|---|---|
| Renamed or dropped column | rules | 100.0% | - | 0.0% | 0.000% | 0.0% | 35,973 | $0.0004 | schema mismatch: missing=['closed_date'] unexpected=['date_closed'] |
| Renamed or dropped column | stats | 100.0% | - | 0.0% | 0.000% | 0.0% | 13,620 | $0.0010 | new column 'date_closed' has the value profile of missing 'closed_date' (overlap 98%) -> l |
| Column type change (numbers arriving as strings) | rules | 100.0% | - | 0.0% | 0.000% | 0.0% | 35,973 | $0.0004 | column 'longitude' dtype str != expected float64 |
| Column type change (numbers arriving as strings) | stats | 100.0% | - | 0.0% | 0.000% | 0.0% | 13,620 | $0.0010 | 'longitude' expected numeric; arrived as text (99% still parse as numbers) |
| Date format switch partway through a batch | rules | 100.0% | 100.0% | 0.0% | 0.000% | 0.0% | 35,973 | $0.0004 | 720 values in 'created_date' not ISO-8601, e.g. 09/06/2023 09:29:26 AM (first at row 1280) |
| Date format switch partway through a batch | stats | 100.0% | 100.0% | 0.0% | 0.000% | 0.0% | 13,620 | $0.0010 | 'created_date': 36% of values change shape from 9999-99-99a99:99:99 to 99/99/9999 99:99:99 |
| Latitude and longitude swapped | rules | 100.0% | 100.0% | 0.0% | 0.000% | 0.0% | 35,973 | $0.0004 | 40 rows outside NYC lat/lon box; 40 look swapped (latitude -73.9124 is a NYC longitude) |
| Latitude and longitude swapped | stats | 100.0% | 100.0% | 0.0% | 0.000% | 0.0% | 13,620 | $0.0010 | 40 rows are >8 robust SDs from the NYC centre but fit it when lat/lon are swapped |
| Exact duplicates | rules | 100.0% | 100.0% | 0.0% | 0.000% | 0.0% | 35,973 | $0.0004 | 40 rows are exact copies of earlier rows (e.g. row 2000) |
| Exact duplicates | stats | 100.0% | 100.0% | 0.0% | 0.000% | 0.0% | 13,620 | $0.0010 | 40 rows share a content hash with an earlier row |
| Near-duplicates (timestamp/text slightly altered) | rules | 100.0% | 62.2% | 50.0% | 0.040% | 0.0% | 35,973 | $0.0004 | 22 rows repeat complaint+descriptor+zip+address of another request within 5 min |
| Near-duplicates (timestamp/text slightly altered) | stats | 100.0% | 91.5% | 70.0% | 0.080% | 0.0% | 13,620 | $0.0010 | 37 rows have >85% text similarity to a same-type, same-ZIP request within 10 min |
| Null spike in one agency's records | rules | 100.0% | 100.0% | 100.0% | 1.545% | 1.2% | 35,973 | $0.0004 | agency DHS: 91% null in 'descriptor' (> 60%) |
| Null spike in one agency's records | stats | 100.0% | 100.0% | 0.0% | 0.000% | 0.0% | 13,620 | $0.0010 | agency DOB: 'incident_zip' null rate 69% vs usual 0% (z=57.1) |
| Closed date earlier than created date | rules | 100.0% | 100.0% | 0.0% | 0.000% | 0.1% | 35,973 | $0.0004 | 40 rows closed before created, e.g. row 5: created 2023-01-01T16:56:45 closed 2022-12-21T2 |
| Closed date earlier than created date | stats | 100.0% | 100.0% | 0.0% | 0.000% | 0.1% | 13,620 | $0.0010 | 40 rows have a resolution time below the reference minimum (0.05th pct = 0s), e.g. -258.3  |
| ZIP code inconsistent with borough | rules | 100.0% | 100.0% | 0.0% | 0.000% | 0.1% | 35,973 | $0.0004 | 40 rows: ZIP prefix contradicts borough, e.g. ZIP 10035 is MANHATTAN but borough=BRONX |
| ZIP code inconsistent with borough | stats | 100.0% | 99.8% | 0.0% | 0.000% | 0.1% | 13,620 | $0.0010 | 40 rows where P(borough/ZIP) < 2%, e.g. ZIP 10035 is MANHATTAN in reference, row says BRON |
| Complaint Type inconsistent with Descriptor | rules | 100.0% | 100.0% | 90.0% | 0.075% | 0.6% | 35,973 | $0.0004 | 42 rows with descriptor not on the allow-list for the complaint type, e.g. Noise - Residen |
| Complaint Type inconsistent with Descriptor | stats | 100.0% | 95.0% | 40.0% | 0.020% | 0.0% | 13,620 | $0.0010 | 38 rows with P(descriptor/complaint) < 0.1%, e.g. Noise - Residential + N/A |
| Resolution Description contradicting Status | rules | 100.0% | 77.0% | 0.0% | 0.000% | 4.8% | 35,973 | $0.0004 | 31 rows: status Open but text says The Police Department responded to the complaint and de |
| Resolution Description contradicting Status | stats | 100.0% | 91.2% | 50.0% | 0.045% | 2.2% | 13,620 | $0.0010 | 38 rows where a text model gives < 5% probability to the stated status |
| Personal data inside free-text fields | rules | 100.0% | 61.0% | 0.0% | 0.000% | 3.2% | 35,973 | $0.0004 | 24 rows with phone/email/name pattern in free text (values masked) |
| Personal data inside free-text fields | stats | 100.0% | 100.0% | 0.0% | 0.000% | 3.5% | 13,620 | $0.0010 | 40 rows contain unseen capitalised words, long digit runs or '@' (possible PII) |
