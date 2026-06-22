SELECT
    transaction_type,
    count() AS total_txn,
    countIf(is_fraud = 1) AS fraud_count,
    round(countIf(is_fraud = 1) / count() * 100, 2) AS fraud_rate_pct
FROM {{ ref('stg_transactions') }}
GROUP BY transaction_type
ORDER BY fraud_count DESC
