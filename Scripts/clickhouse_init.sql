CREATE DATABASE IF NOT EXISTS paysim_db;

CREATE TABLE IF NOT EXISTS paysim_db.transactions_s3 (
    step Int32,
    type String,
    amount Float32,
    nameOrig String,
    oldbalanceOrg Float32,
    newbalanceOrig Float32,
    nameDest String,
    oldbalanceDest Float32,
    newbalanceDest Float32,
    isFraud Int8,
    isFlaggedFraud Int8,
    isUnauthorized Int8
)
ENGINE = S3('http://localstack:4566/paysim-transactions/data/*.parquet', 'test', 'test', 'Parquet');

CREATE TABLE IF NOT EXISTS paysim_db.transactions_local
ENGINE = MergeTree()
ORDER BY (step, type)
AS SELECT * FROM paysim_db.transactions_s3 WHERE 0;
