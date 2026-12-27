# Zippto Night Owl – Data Quality Audit

## 1. Raw Dataset Overview

Total raw order rows: 340,249

| Status | Raw records |
|---|---:|
| Delivered | 321,328 |
| Refunded | 10,128 |
| Cancelled | 8,793 |
| **Total** | **340,249** |

## 2. Cleaning Summary

| Quality check | Result |
|---|---:|
| Raw order rows | 340,249 |
| UTC timestamp rows | 102,224 |
| Duplicate rows removed | 3,702 |
| Test orders removed | 900 |
| Refund records after deduplication | 10,005 |
| Final delivered orders | 316,981 |

## 3. Validation Results

- No missing values in order IDs, customer IDs, store IDs, rider IDs, cities, timestamps, financial fields, or hour bands.
- Promo code was missing in 259,991 records. This is treated as an optional field.
- City names were standardized into Bengaluru, Mumbai, Gurugram, and Hyderabad.
- UTC timestamps were converted to Indian Standard Time (IST).
- Orders were classified into Day and Night hour bands.
- Refund records were linked to their original orders using order IDs.

## 4. Final Dataset Distribution

| Hour band | Orders |
|---|---:|
| Day | 287,638 |
| Night | 29,343 |
| **Total** | **316,981** |

## 5. Conclusion

The cleaned dataset contains 316,981 delivered orders with no missing values in the required analytical fields. Duplicate records, test orders, refunds, timestamps, and city names were handled before business analysis. The cleaned dataset was validated before loading into SQLite for SQL analysis and dashboard development.