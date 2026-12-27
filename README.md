\# Zippto Night Owl — Night-Time Delivery Analytics



\## Project Overview



Zippto Night Owl is an end-to-end data analytics project that studies the business performance of a food delivery platform, with a focus on night-time operations.



The project analyzes order patterns, customer behaviour, delivery performance, refunds, unit economics, and the impact of a free-delivery experiment. It combines Python, SQL, machine learning, and an interactive Streamlit dashboard to turn raw operational data into business insights.



\## Business Problem



Night-time delivery can increase order volume, but it may also create additional operating costs.



The key business questions are:



\- How does night-time performance compare with daytime performance?

\- Which cities perform better during night operations?

\- Are night-time orders profitable?

\- Does free delivery improve customer activity?

\- Which customers are valuable or at risk of becoming inactive?

\- Can night-time demand be forecast?

\- Which refund transactions should be reviewed?



\## Dataset and Data Preparation



The project uses a dataset containing approximately 340,000 raw order records across four cities:



\- Bengaluru

\- Mumbai

\- Gurugram

\- Hyderabad



Data preparation includes:



\- Removing duplicate records.

\- Removing test orders.

\- Standardizing city names.

\- Converting UTC timestamps into Indian Standard Time (IST).

\- Separating refund records and linking them to their original orders.

\- Retaining delivered orders for the main analysis.



After cleaning, the dataset contains \*\*316,981 delivered orders\*\*.



\## Technology Stack



| Area | Tools |

|---|---|

| Programming | Python |

| Data Analysis | Pandas, NumPy |

| Database | SQLite |

| Querying | SQL |

| Machine Learning | Scikit-learn |

| Forecasting | Random Forest |

| Customer Segmentation | K-Means Clustering |

| Anomaly Detection | Isolation Forest |

| Visualization | Plotly, Matplotlib |

| Interactive Dashboard | Streamlit |

| Testing | Pytest |



\## Project Modules



\### 1. Data Profiling and Cleaning

Examines raw data quality, removes duplicates and test orders, standardizes fields, and prepares the cleaned dataset.



\### 2. SQL Business Analysis

Answers business questions involving order volume, GMV, average order value, delivery performance, refunds, and contribution margin.



\### 3. Experiment Analysis

Compares the control and free-delivery groups using order frequency, conversion, average order value, and variable margin.



\### 4. Unit Economics

Calculates revenue, rider costs, packaging costs, night-store costs, and contribution margin for day and night operations.



\### 5. Advanced SQL Analytics

Includes customer RFM analysis, cohort retention, city performance, and hourly performance.



\### 6. Customer Segmentation

Uses K-Means clustering to identify customer groups based on recency, order frequency, and monetary value.



\### 7. Night Demand Forecasting

Compares a Random Forest model with a seasonal-naive baseline to estimate night-time order demand.



\### 8. Refund Anomaly Detection

Uses Isolation Forest to flag unusual refund transactions for further investigation. A flagged transaction is not proof of fraud.



\### 9. Interactive Dashboard

Provides filters, KPI comparisons, interactive charts, customer and order drill-downs, forecast views, anomaly monitoring, and data downloads.



\## Key Findings



The following findings are based on the cleaned dataset and the project's analysis:



\- \*\*316,981\*\* delivered orders remained after cleaning.

\- Night-time orders accounted for \*\*29,343\*\* orders in the launch-period analysis.

\- Night-time average order value was approximately \*\*₹475.08\*\*, compared with \*\*₹575.30\*\* during the day.

\- Night-time on-time delivery was \*\*80.31%\*\*, compared with \*\*66.58%\*\* during the day.

\- Daytime contribution margin was approximately \*\*₹94.88 per order\*\*.

\- Night-time contribution margin was approximately \*\*-₹24.36 per order\*\* after the estimated night-store costs.

\- The free-delivery experiment showed higher order frequency, but its conversion difference was not statistically significant.

\- The experiment's variable margin per assigned user was lower in the treatment group.

\- The customer segmentation analysis identified two clusters with different recency, frequency, and spending patterns.

\- The Random Forest demand model achieved a lower MAE than the seasonal-naive baseline on the project's test period.



\## Important Analytical Notes



\- Night-time is defined as 00:00–04:00 IST.

\- The launch-period analysis starts on 28 September 2026.

\- The dataset ends on 22 November 2026.

\- The demand forecast is a historical projection based on the dataset cutoff, not a live forecast.

\- The Random Forest forecast evaluation uses a limited test period and should be treated as preliminary.

\- Refunds are deducted from the GMV base in the project's net-revenue calculation. This is an analytical assumption and should be validated against the business's accounting policy.

\- Refund anomaly flags indicate records for review, not confirmed fraudulent activity.

\- Customer clusters are descriptive segments, not independently validated customer personas.



\## Running the Project



\### 1. Install dependencies



```bash

python -m pip install -r requirements.txt

```



\### 2. Run the data preparation and analysis scripts



Run the scripts from the project root in the required order, after placing the permitted source data files in the expected data folders.



```bash

python src/01\_data\_profile.py

python src/02\_data\_cleaning.py

python src/03\_load\_database.py

python src/04\_run\_sql.py

python src/05\_experiment\_analysis.py

python src/06\_bonus\_analysis.py

python src/07\_forecast.py

python src/09\_unit\_economics.py

python src/10\_advanced\_sql\_analytics.py

python src/11\_customer\_segmentation.py

python src/12\_night\_demand\_forecast.py

python src/13\_refund\_anamoly\_detection.py

```



\### 3. Launch the interactive dashboard



```bash

python -m streamlit run src/15\_powerbi\_dashboard.py

```



\### 4. Run automated tests



```bash

python -m pytest tests -v

```



\## Project Validation



The project includes automated validation tests for:



\- Database and required tables.

\- Cleaned order data quality.

\- Expected cleaned order count.

\- Data quality audit.

\- Advanced analytics outputs.

\- Customer segmentation outputs.

\- Forecast outputs.

\- Refund anomaly outputs.

\- Unit economics outputs.

\- Experiment analysis outputs.



Latest test result: \*\*13 passed\*\*.



\## Repository Structure



```text

Zippto\_Night\_Owl/

│

├── data/

│   └── processed\_output/

├── database/

├── notebooks/

├── outputs/

├── reports/

├── sql/

├── src/

├── tests/

│   └── test\_project\_validation.py

├── .streamlit/

├── .gitignore

├── requirements.txt

└── README.md

```



\## Future Improvements



\- Add automated model retraining and monitoring.

\- Improve forecast validation with additional historical data.

\- Add more detailed experiment statistical analysis.

\- Improve dashboard performance for larger datasets.

\- Validate unit economics assumptions with business stakeholders.



\## Conclusion



Zippto Night Owl demonstrates an end-to-end analytics workflow, from raw data preparation and SQL analysis to machine learning, business interpretation, automated testing, and interactive reporting.



The main objective is to help identify the operational and financial factors that influence night-time delivery performance and support data-driven business decisions.

