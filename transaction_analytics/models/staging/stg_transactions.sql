SELECT
    step,                      
    type AS transaction_type,
    amount,
    nameOrig AS sender_account,
    oldbalanceOrg AS sender_balance_before,
    newbalanceOrig AS sender_balance_after,
    nameDest AS receiver_account,
    oldbalanceDest AS receiver_balance_before,
    newbalanceDest AS receiver_balance_after,
    isFraud AS is_fraud,
    isFlaggedFraud AS is_flagged_fraud
FROM {{ source('paysim', 'transactions_s3') }}
WHERE step IS NOT NULL
