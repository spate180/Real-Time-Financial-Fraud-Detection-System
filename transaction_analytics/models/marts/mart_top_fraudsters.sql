SELECT
    sender_account,
    count() AS fraud_txn_count,
    sum(amount) AS total_fraud_amount
FROM {{ ref('stg_transactions') }}
WHERE is_fraud = 1
GROUP BY sender_account
ORDER BY fraud_txn_count DESC
LIMIT 20
