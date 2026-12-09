-- Top 10 accounts by spend in the last 7 days
SELECT account_id, SUM(amount) AS spend
FROM daily_usage
WHERE usage_date >= CURRENT_DATE - INTERVAL '7 days'
GROUP BY account_id ORDER BY spend DESC LIMIT 10;

-- Daily revenue by usage type with day-over-day change
SELECT usage_date, usage_type, SUM(amount) AS revenue,
       SUM(amount) - LAG(SUM(amount)) OVER (PARTITION BY usage_type ORDER BY usage_date) AS change
FROM daily_usage GROUP BY usage_date, usage_type ORDER BY usage_date, usage_type;
