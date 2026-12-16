CivicPulse – Design Document
 
1. Introduction
The CivicPulse project aims to develop a Service Analytics Platform for Aravali Estates Facility Services Private Limited.
The platform will analyse service requests from 14 residential societies, measure completion performance, identify SLA breaches and calculate penalty exposure according to each site's contract.
The system will use Python, DuckDB, Parquet, Pandas/Polars and Streamlit.
2. Database Design
DuckDB will be used as the analytical database. The data will be organised into raw, rejects, run log, fact, dimension and daily tables.
3. Tables
3.1 Raw Table
Table Name: raw_requests
Stores the original service request records received from the monthly source files.
Columns:
•	REQ_NO – Unique request reference number.
•	RAISED_ON – Date and time when the request was opened.
•	COMPLETED_ON – Date and time when the request was completed.
•	CATEGORY – Service request category.
•	SITE – Residential society name.
•	STATUS – Current request status.
•	SOURCE – Request submission channel.
•	RESIDENT – Resident name.
•	MOBILE – Resident mobile number.
•	FLAT – Flat or tower reference.
•	PRIORITY – Priority entered in the source file.
•	SOURCE_FILE – Name of the original file.
•	LOAD_MONTH – Month of the imported file.
3.2 Rejects Table
Table Name: rejected_requests
Stores records that fail validation or are excluded from service-request analysis, along with their reason codes.
Columns:
•	REJECT_ID – Unique reject record ID.
•	REQ_NO – Request reference number.
•	SOURCE_FILE – Original source file name.
•	REASON_CODE – Validation or exclusion reason.
•	REASON_DESCRIPTION – Explanation of the issue.
•	RAW_RECORD – Original rejected record.
•	REJECTED_AT – Date and time of rejection.
3.3 Run Log Table
Table Name: load_run_log
Stores information about every data-loading operation.
Columns:
•	RUN_ID – Unique loading run ID.
•	FILE_NAME – Name of the imported file.
•	MONTH – Data month.
•	ROWS_READ – Total rows read.
•	ROWS_LOADED – Successfully loaded rows.
•	ROWS_SET_ASIDE – Rows rejected or excluded.
•	START_TIME – Loading start time.
•	END_TIME – Loading completion time.
•	TIME_TAKEN – Total loading duration.
•	RUN_STATUS – Success or failure status.
3.4 Fact Table
Table Name: fact_requests
Stores cleaned and validated service request information for analytics.
Columns:
•	REQUEST_ID – Unique request ID.
•	REQ_NO – Request reference number.
•	SITE_ID – Reference to the site dimension.
•	CATEGORY_ID – Reference to the category dimension.
•	DATE_ID – Reference to the calendar dimension.
•	RAISED_ON – Request opening timestamp.
•	COMPLETED_ON – Request completion timestamp.
•	PRIORITY – Standardised priority.
•	STATUS – Standardised request status.
•	FLAT – Flat or common-area reference.
•	SOURCE – Request submission channel.
•	IS_EMERGENCY – Indicates whether the request is P1.
•	IS_ON_HOLD – Indicates current hold status.
•	COMPLETION_HOURS – Time taken to complete the request.
•	IS_SLA_BREACH – Indicates whether the request breached its contract time.
•	PENALTY_EXPOSURE – Calculated penalty exposure.
3.5 Dimension Tables
A. Site Dimension
Table Name: dim_site
•	SITE_ID – Unique site identifier.
•	SITE_NAME – Residential society name.
•	SITE_CODE – Site identification code.
B. Category Dimension
Table Name: dim_category
•	CATEGORY_ID – Unique category identifier.
•	CATEGORY_NAME – Service request category.
•	PRIORITY – Standard priority assigned to the category.
C. Calendar Dimension
Table Name: dim_calendar
•	DATE_ID – Unique date identifier.
•	FULL_DATE – Complete calendar date.
•	DAY – Day of the month.
•	MONTH – Month number.
•	MONTH_NAME – Month name.
•	QUARTER – Calendar quarter.
•	YEAR – Calendar year.
D. Contract Targets Table
Table Name: dim_contract_targets
•	TARGET_ID – Unique target identifier.
•	SITE_ID – Site reference.
•	PRIORITY – Request priority.
•	ALLOWED_HOURS – Contractually allowed completion time.
•	CLOCK_TYPE – All hours or working hours.
•	PENALTY_RATE – Penalty rate.
•	MONTHLY_CAP – Maximum monthly penalty.
3.6 Daily Table
Table Name: daily_request_summary
Stores daily service request summaries by site and category.
Columns:
•	SUMMARY_DATE – Summary date.
•	SITE_ID – Site reference.
•	CATEGORY_ID – Category reference.
•	REQUESTS_OPENED – Number of requests opened.
•	REQUESTS_CLOSED – Number of requests completed.
•	REQUESTS_OPEN – Number of requests still open.
•	PENDING_AGE_HOURS – Age of pending requests.
•	SLA_BREACH_COUNT – Number of SLA breaches.
•	EMERGENCY_COUNT – Number of emergency requests.
 
4. Row-Check Reason Codes
Every invalid or excluded record will be assigned a reason code so that the team can identify why it was set aside.
Reason Code	Name	One-line Meaning
RC001	MISSING_REQUEST_ID	Request number is missing.
RC002	INVALID_DATE_FORMAT	Request date cannot be parsed correctly.
RC003	COMPLETION_BEFORE_OPENING	Completion date is earlier than the opening date.
RC004	UNKNOWN_CATEGORY	Category does not match the approved category list.
RC005	UNKNOWN_SITE	Site name cannot be matched with the approved site list.
RC006	INVALID_STATUS	Request status contains an unrecognised value.
RC007	INVALID_PRIORITY	Priority cannot be mapped to the approved priority list.
RC008	DUPLICATE_REQUEST	Duplicate request record requiring duplicate resolution.
RC009	TEST_RECORD	Record is marked as TEST and is not a genuine service request.
RC010	NON_SERVICE_REQUEST	Amenity bookings and visitor passes are excluded from service analysis.
RC011	INVALID_RECORD_STRUCTURE	Record does not contain the required structure or columns.
 
5. Data Validation Rules
1.	Every input file must be checked before processing.
2.	Request numbers must be available.
3.	Date formats must be standardised.
4.	Completion time must not be earlier than opening time.
5.	Site and category names must match approved reference data.
6.	Priority must be assigned using the approved category-to-priority mapping.
7.	Duplicate requests from different channels must be treated as one request.
8.	TEST records, amenity bookings and visitor passes must be excluded from service analytics.
9.	No rejected record should be silently deleted or corrected.
10.	Original raw files must remain unchanged.
6. Data Processing Workflow
1.	Receive the monthly source files.
2.	Store the original files in the raw data location.
3.	Load the records into DuckDB.
4.	Perform data validation and standardisation.
5.	Store invalid or excluded records in the rejects table with reason codes.
6.	Store successful records in the fact and dimension tables.
7.	Generate daily summaries.
8.	Calculate SLA performance and penalty exposure.
9.	Display the results through the Streamlit dashboard.
7. Data Quality and Monitoring
For every loading operation, the system will maintain a run log containing the file name, rows read, rows loaded, rows set aside and processing time.
The following condition must always be satisfied:
Rows Read = Rows Loaded + Rows Set Aside
The system must also support reloading a monthly file without creating duplicate records or losing corrections.
8. Security and Privacy
•	Resident names and mobile numbers must not appear in dashboards or reports.
•	Raw data files must not be committed to GitHub.
•	Original source files must remain unchanged.
•	Every correction must be implemented through documented processing rules.
9. Assumptions and Open Points
1.	The client will provide the category-to-priority mapping.
2.	Working-hour definitions must be confirmed for applicable sites.
3.	Completion timestamps recorded at shift end need verification.
4.	Emergency response-time measurement needs clarification.
5.	Historical hold duration cannot be reliably calculated from current status alone.
10. Conclusion
This design provides a structured approach to storing, validating and analysing service request data using DuckDB.
It will help Aravali Estates monitor service performance, identify SLA breaches, calculate penalty exposure and generate reliable monthly site statements and management dashboards.

