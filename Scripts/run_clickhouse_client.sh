#!/bin/bash
echo "--- Connecting to ClickHouse Client (Database: paysim_db) ---"

docker exec -it clickhouse clickhouse-client --database paysim_db \
    --query "SHOW TABLES; SELECT '--- Table transactions_s3 is ready ---' as status; SELECT count() FROM transactions_s3;"

docker exec -it clickhouse clickhouse-client --database paysim_db
