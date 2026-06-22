SELECT
    count() AS total_transactions,
    countIf(is_fraud = 1) AS total_fraud,
    round(countIf(is_fraud = 1) / count() * 100, 2) AS fraud_rate_pct,
    sum(amount) AS total_amount,
    sumIf(amount, is_fraud = 1) AS total_fraud_amount
FROM {{ ref('stg_transactions') }}
