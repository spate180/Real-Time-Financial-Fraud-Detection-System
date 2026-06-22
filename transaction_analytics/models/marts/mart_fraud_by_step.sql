SELECT
    step,
    count() AS total_txn,
    countIf(is_fraud = 1) AS fraud_count,
    sumIf(amount, is_fraud = 1) AS fraud_amount
FROM {{ ref('stg_transactions') }}
GROUP BY step
ORDER BY step