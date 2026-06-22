{{ config(materialized='table') }}

SELECT
    sender_account,
    receiver_account,
    step,
    step % 24 AS hour_of_day,
    -- encoding
    CASE 
        WHEN transaction_type = 'TRANSFER' THEN 1
        WHEN transaction_type = 'CASH_OUT' THEN 2
        WHEN transaction_type = 'CASH_IN' THEN 3
        WHEN transaction_type = 'PAYMENT' THEN 4
        WHEN transaction_type = 'DEBIT' THEN 5
        ELSE 0 
    END AS type_code,

    amount,

    (sender_balance_before - amount) - sender_balance_after AS diff_orig_balance,
    (receiver_balance_before + amount) - receiver_balance_after AS diff_dest_balance,
    if(startsWith(receiver_account, 'M'), 1, 0) AS is_dest_merchant,

    -- target
    is_fraud

FROM {{ ref('stg_transactions') }}
