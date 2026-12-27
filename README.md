Zippto Night Delivery Analysis
Overview
Zippto is a 10-minute grocery delivery app that launched midnight-to-4 AM delivery in four cities on 28 September 2026. This project evaluates whether night delivery is profitable and whether free delivery improves customer behavior or contribution.

The analysis covers orders from 3 August to 22 November 2026, with the post-launch business analysis covering 28 September to 22 November 2026. Night is defined as 00:00–04:00 IST.
Key Findings
- Night delivery lost ₹6.3 lakh over 8 weeks, or ₹21.52 per order, after store cost.
- Night orders earned ₹48.71 per order before store cost, while store cost was ₹70.23 per order.
- All four cities had negative night contribution after store cost. Hyderabad was worst at −₹52.14 per night order, followed by Gurugram at −₹50.65.
- Free delivery increased night orders per assigned user by 14.85% over eight weeks, but the lift declined from 36.6% in week 1 to approximately 0% in week 8.
- Free delivery reduced contribution per assigned user by ₹7.47 before store cost and by ₹14.16 with allocated store cost.
- Recommendation: Stop blanket free delivery and run a time-limited test of a modified night service. Consolidate night stores in Hyderabad and Gurugram first, and continue only if the service reaches break-even. Close night delivery if the test fails.
Dashboard

The Power BI dashboard is titled Zippto Night Owl Dashboard. It includes filters for city, hour band, week and experiment group, and visuals covering:
1. Night vs. day orders
2. City profitability and contribution margin per order
3. Weekly night orders: free-delivery vs. control
4. Experiment outcomes, including average contribution and GMV
 
Data Quality and Cleaning
- Removed 3,702 duplicate order_id rows, keeping one record when business fields agreed.
- Removed 900 test orders after deduplication.
- Converted 102,224 UTC timestamps (trailing Z) to IST by adding 5 hours 30 minutes.
- Normalized 13 city spellings to four cities.
- Linked refund rows to their original orders.
- Excluded cancelled orders from delivered-order metrics.
- Final cleaned data contained 316,981 delivered orders, 10,005 refund rows and 8,661 cancelled orders.
Unit Economics
Contribution is calculated as:

22% × (GMV − discount) + delivery fee − rider cost − ₹7 packaging − night store cost

Night store cost was calculated as:

₹2,300 × 16 stores × 56 nights = ₹20,60,800
Metric	Night	Day
GMV	₹1,39,40,154	₹8,30,63,651
Discounts	₹3,18,079	₹16,93,107
Net revenue	₹33,36,582	₹2,00,67,265
Rider cost	₹17,01,894	₹50,26,270
Packaging	₹2,05,401	₹10,10,681
Store cost	₹20,60,800	₹0
Contribution	−₹6,31,513	₹1,40,30,314


Experiment
Users were assigned on 28 September 2026:
- Free delivery group: 21,098 users
- Control group: 20,902 users
Free delivery applied to night orders. The analysis uses customers as the unit of analysis.

The experiment found a statistically significant increase in night orders per assigned user, but contribution was lower in the free-delivery group. The weekly lift faded by week 8. The experiment tests free delivery, not night delivery itself, so it does not prove whether night delivery creates long-term customer habit or retention.

Project Files
File	Purpose
zippto_analysis.py	Data cleaning and SQL analysis for the 12 business questions
economics_experiment.py	Unit economics and experiment analysis
dashboard.py	Dashboard app / visualization code (as listed in the repository)
dash_night_customers.csv	Dashboard summarized data
dash_summary.csv	Dashboard summarized data
dash_users.csv	Dashboard summarized data
Zippto_CFO_Memo.pdf	CFO memo, recommendation and financial scenarios
Zippto_Report.pdf	Business analysis report with data quality, results, experiment and SQL appendix
final.mp4	Project presentation / walkthrough video
README.md	Project documentation
Dataset
Download the dataset ZIP:

Requirements
Install these Python packages before running the project:
- pandas — data cleaning and analysis
- numpy — numerical calculations
- duckdb — SQL queries and data analysis
- streamlit — interactive dashboard app
- plotly — dashboard charts and visualizations

Power BI Desktop is also needed to open and explore the Power BI dashboard.
Run the Analysis
Place the seven source data files in the project folder after downloading and extracting the dataset. Install the Python packages listed above:
pip install pandas numpy duckdb streamlit plotly
Run the cleaning and 12-question analysis:
python zippto_analysis.py .
Run the unit economics and experiment analysis:
python economics_experiment.py .

Limitations
- The analysis covers eight post-launch weeks; long-term retention and habit effects cannot be established.
- The experiment tests free delivery, not night delivery itself.
- Refunds are not deducted from contribution; including them would worsen the night result.
- Fixed overheads beyond the listed costs are excluded.
- Store costs are assumed avoidable if night operations stop; Finance should confirm this assumption.
- Experiment statistics were produced by one script and have not been independently reproduced.
