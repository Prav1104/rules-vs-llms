# Data profile - nyc311_2023.csv (300,000 rows)

| Check | Rows | % | Note |
|---|---|---|---|
| Closed date earlier than created date | 381 | 0.127% |  |
| Closed date in the far past (< 2000) or future (> 2025) | 156 | 0.052% |  |
| Created and closed at the exact same second | 5,328 | 1.776% | often auto-closed or placeholder |
| Status Closed but no closed date | 1,953 | 0.651% |  |
| Open-type status but has a closed date | 508 | 0.169% |  |
| Lat/lon present but outside NYC bounding box | 0 | 0.000% |  |
| Lat/lon missing | 4,103 | 1.368% |  |
| ZIP missing or not 5 digits | 3,204 | 1.068% |  |
| ZIP prefix contradicts borough | 188 | 0.063% |  |
| Borough 'Unspecified' or missing | 259 | 0.086% |  |
| Duplicate unique_key | 0 | 0.000% |  |
| Exact duplicate rows | 0 | 0.000% |  |
| Near-duplicate requests (same type+descriptor+ZIP+address within 5 min) | 10,811 | 3.604% | many are genuine repeat callers - not all are errors |
| Complaint type with inconsistent casing/spelling variants | 6,988 | 2.329% | 2 complaint types have >1 spelling |
| Resolution text contradicts status (keyword rule) | 14,339 | 4.780% |  |
| Phone/email/name pattern in free text | 9,499 | 3.166% | examples withheld (PII) |
| Descriptor missing | 3,841 | 1.280% |  |

## Null rate per column

| Column | Null % |
|---|---|
| unique_key | 0.00% |
| created_date | 0.00% |
| closed_date | 1.74% |
| agency | 0.00% |
| agency_name | 0.00% |
| complaint_type | 0.00% |
| descriptor | 1.28% |
| location_type | 10.36% |
| incident_zip | 1.07% |
| incident_address | 3.28% |
| city | 5.14% |
| status | 0.00% |
| resolution_description | 0.80% |
| borough | 0.00% |
| latitude | 1.37% |
| longitude | 1.37% |

## Examples

**Closed date earlier than created date**
- `{'unique_key': '56679057', 'created_date': '2023-02-01T12:43:00', 'closed_date': '2023-01-31T12:42:00', 'agency': 'DOT'}`
- `{'unique_key': '56679140', 'created_date': '2023-02-01T08:07:00', 'closed_date': '2023-01-31T08:06:00', 'agency': 'DOT'}`
- `{'unique_key': '56679524', 'created_date': '2023-02-01T12:39:00', 'closed_date': '2023-01-27T12:39:00', 'agency': 'DOT'}`

**Closed date in the far past (< 2000) or future (> 2025)**
- `{'unique_key': '56416054', 'closed_date': '2026-07-16T10:00:00'}`
- `{'unique_key': '56417515', 'closed_date': '2026-07-16T10:00:00'}`
- `{'unique_key': '56471480', 'closed_date': '2026-06-08T00:00:00'}`

**Created and closed at the exact same second**
- `{'unique_key': '56412696', 'created_date': '2023-01-01T22:26:23', 'closed_date': '2023-01-01T22:26:23', 'agency': 'DOHMH'}`
- `{'unique_key': '56412810', 'created_date': '2023-01-01T13:58:07', 'closed_date': '2023-01-01T13:58:07', 'agency': 'DOHMH'}`
- `{'unique_key': '56413014', 'created_date': '2023-01-01T13:52:36', 'closed_date': '2023-01-01T13:52:36', 'agency': 'DOHMH'}`

**Status Closed but no closed date**
- `{'unique_key': '57915667', 'status': 'Closed', 'closed_date': nan}`
- `{'unique_key': '57941388', 'status': 'Closed', 'closed_date': nan}`
- `{'unique_key': '57945288', 'status': 'Closed', 'closed_date': nan}`

**Open-type status but has a closed date**
- `{'unique_key': '56470950', 'status': 'Assigned', 'closed_date': '2023-01-10T00:00:00'}`
- `{'unique_key': '56471267', 'status': 'Unspecified', 'closed_date': '2023-01-10T12:52:25'}`
- `{'unique_key': '56475515', 'status': 'Assigned', 'closed_date': '2023-01-09T00:00:00'}`

**Lat/lon missing**
- `{'unique_key': '56408061', 'incident_address': nan, 'borough': 'BROOKLYN'}`
- `{'unique_key': '56412433', 'incident_address': nan, 'borough': 'BROOKLYN'}`
- `{'unique_key': '56412512', 'incident_address': nan, 'borough': 'BROOKLYN'}`

**ZIP missing or not 5 digits**
- `{'unique_key': '56408061', 'incident_address': nan, 'borough': 'BROOKLYN'}`
- `{'unique_key': '56412433', 'incident_address': nan, 'borough': 'BROOKLYN'}`
- `{'unique_key': '56412512', 'incident_address': nan, 'borough': 'BROOKLYN'}`

**ZIP prefix contradicts borough**
- `{'unique_key': '56413505', 'incident_zip': '10463', 'borough': 'MANHATTAN', 'city': 'NEW YORK'}`
- `{'unique_key': '56585488', 'incident_zip': '10463', 'borough': 'MANHATTAN', 'city': 'NEW YORK'}`
- `{'unique_key': '56585682', 'incident_zip': '10463', 'borough': 'MANHATTAN', 'city': 'NEW YORK'}`

**Borough 'Unspecified' or missing**
- `{'unique_key': '56414169', 'incident_zip': nan, 'borough': 'Unspecified'}`
- `{'unique_key': '56416657', 'incident_zip': nan, 'borough': 'Unspecified'}`
- `{'unique_key': '56470716', 'incident_zip': nan, 'borough': 'Unspecified'}`

**Near-duplicate requests (same type+descriptor+ZIP+address within 5 min)**
- `{'unique_key': '56411233', 'created_date': '2023-01-01T00:18:00', 'complaint_type': 'Traffic Signal Condition', 'incident_address': nan}`
- `{'unique_key': '56412531', 'created_date': '2023-01-01T13:08:15', 'complaint_type': 'Illegal Parking', 'incident_address': '700 CORTELYOU ROAD'}`
- `{'unique_key': '56412540', 'created_date': '2023-01-01T20:35:58', 'complaint_type': 'Panhandling', 'incident_address': '226 EAST  122 STREET'}`

**Complaint type with inconsistent casing/spelling variants**
- `{'complaint_type': 'PLUMBING'}`
- `{'complaint_type': 'Elevator'}`
- `{'complaint_type': 'Elevator'}`

**Resolution text contradicts status (keyword rule)**
- `{'unique_key': '56408676', 'status': 'Closed', 'resolution_description': 'The Department of Sanitation does NOT have jurisdiction over vehicles (abandoned or otherwise) that have license plates affixed to them. Your request will be referred to the NYPD for further action.'}`
- `{'unique_key': '56410345', 'status': 'Closed', 'resolution_description': 'The Department of Sanitation does NOT have jurisdiction over vehicles (abandoned or otherwise) that have license plates affixed to them. Your request will be referred to the NYPD for further action.'}`
- `{'unique_key': '56412505', 'status': 'Closed', 'resolution_description': 'The complaint you filed is a duplicate of a condition already reported by another tenant for a building-wide condition. The original complaint is still open. HPD may attempt to contact you to verify the correction of the condition or may conduct an inspection of your unit if the original complainant is not available for verification.'}`

**Descriptor missing**
- `{'unique_key': '56412729', 'complaint_type': 'Homeless Person Assistance'}`
- `{'unique_key': '56412763', 'complaint_type': 'Homeless Person Assistance'}`
- `{'unique_key': '56413019', 'complaint_type': 'Homeless Person Assistance'}`

## Status values

- Closed: 296,217
- In Progress: 3,001
- Pending: 315
- Open: 198
- Assigned: 121
- Unspecified: 105
- Started: 43