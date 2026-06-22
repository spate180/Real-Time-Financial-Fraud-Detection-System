import os
import sys
import logging
import pickle
import time
import requests
from typing import Optional
from colorama import Fore, Style, init
from pyspark.sql import SparkSession
from pyspark.sql.functions import split, col, expr
from pyspark.sql.types import StructType, StructField, StringType, IntegerType, FloatType
from pyspark.sql.dataframe import DataFrame
import pandas as pd

class Background_colors:
    RED = "\033[41m"
    GREEN = "\033[42m"
    YELLOW = "\033[43m"
    BLUE = "\033[44m"
    MAGENTA = "\033[45m"
    CYAN = "\033[46m"
    END = "\033[0m"

VERBOSE = True

LOG_FILE = os.environ.get("LOG_FILE", "logs/run_spark.log")
S3_BUCKET = os.environ.get("S3_BUCKET", "paysim-transactions")
CHECKPOINT_PATH = os.environ.get("CHECKPOINT_PATH", "checkpoints/paysim-transactions-v2")
S3_ENDPOINT = os.environ.get("S3_ENDPOINT", "http://localhost:4566")
S3_ACCESS_KEY = os.environ.get("S3_ACCESS_KEY", "test")
S3_SECRET_KEY = os.environ.get("S3_SECRET_KEY", "test")
KAFKA_BOOTSTRAP_SERVERS = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                    filename=LOG_FILE,
                    filemode="a")
logger = logging.getLogger("spark_streaming")

def verbose_output(message: str) -> None:
    if VERBOSE:
        print(f"{message}{Background_colors.END}")


# === LOAD MODEL ===
try:
    with open("/app/spark_streaming/fraud_xgboost.pkl", "rb") as f:
        model = pickle.load(f)
    print("[INFO] Model loaded successfully")
except Exception as e:
    print(f"[WARNING] Could not load model: {e}. Skipping ML prediction.")
    model = None




# === LOG METRICS TO CLICKHOUSE ===
def log_metrics_to_clickhouse(batch_id, latency, capture_rate, total_fraud):
    try:
        url = "http://clickhouse:8123/?database=paysim_db"
        headers = {
            "X-ClickHouse-User": "default",
            "X-ClickHouse-Key": "123456"
        }
        setup_sql = """CREATE TABLE IF NOT EXISTS model_metrics (
            timestamp DateTime DEFAULT now(),
            batch_id Int64,
            latency_ms Float64,
            capture_rate Float64,
            fraud_count Int64
        ) ENGINE = MergeTree() ORDER BY timestamp"""
        requests.post(url, data=setup_sql, headers=headers)

        insert_sql = f"INSERT INTO model_metrics (batch_id, latency_ms, capture_rate, fraud_count) VALUES ({batch_id}, {latency}, {capture_rate}, {total_fraud})"
        response = requests.post(url, data=insert_sql, headers=headers)
        if response.status_code != 200:
            print(f"[ClickHouse Error] {response.text}")
    except Exception as e:
        print(f"[ERROR] log_metrics_to_clickhouse failed: {e}")


# === PROCESS EACH MICRO-BATCH ===
def process_batch(batch_df, batch_id):
    start_time = time.time()
    if not batch_df.isEmpty():
        # Convert to Pandas to run XGBoost directly
        pdf = batch_df.toPandas()

        # Feature engineering
        pdf["hour_of_day"] = pdf["step"] % 24
        type_map = {"TRANSFER": 1, "CASH_OUT": 2, "CASH_IN": 3, "PAYMENT": 4}
        pdf["type_code"] = pdf["type"].map(type_map).fillna(0).astype(int)
        pdf["diff_orig_balance"] = (pdf["oldbalanceOrg"] - pdf["amount"]) - pdf["newbalanceOrig"]
        pdf["diff_dest_balance"] = (pdf["oldbalanceDest"] + pdf["amount"]) - pdf["newbalanceDest"]
        pdf["is_dest_merchant"] = pdf["nameDest"].str.startswith("M").astype(int)

        # Run ML prediction directly on Pandas DataFrame
        FEATURE_COLS = ["step", "hour_of_day", "type_code", "amount",
                        "diff_orig_balance", "diff_dest_balance", "is_dest_merchant"]
        if model is not None:
            pdf["prediction"] = model.predict(pdf[FEATURE_COLS])
        else:
            pdf["prediction"] = 0

        # Compute metrics
        latency = (time.time() - start_time) * 1000
        actual_fraud = int(pdf["isFraud"].sum())
        correct_preds = int(((pdf["isFraud"] == 1) & (pdf["prediction"] == 1)).sum())
        capture_rate = (correct_preds / actual_fraud * 100) if actual_fraud > 0 else 100.0

        # Write to S3
        result_df = batch_df.sparkSession.createDataFrame(pdf)
        result_df.write.mode("append").parquet(f"s3a://paysim-transactions/data/")

        # Log metrics to ClickHouse
        log_metrics_to_clickhouse(batch_id, latency, capture_rate, actual_fraud)

        verbose_output(f"{Background_colors.GREEN}>>> BATCH {batch_id} | Latency: {latency:.2f}ms | Capture Rate: {capture_rate:.2f}%")


def create_spark_session() -> SparkSession:
    try:
        spark = SparkSession.builder \
            .appName("SparkStreamingToLocalStackS3") \
            .config("spark.jars.packages", "org.apache.hadoop:hadoop-aws:3.3.4,com.amazonaws:aws-java-sdk-bundle:1.12.262,org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.1") \
            .config("spark.hadoop.fs.s3a.endpoint", S3_ENDPOINT) \
            .config("spark.hadoop.fs.s3a.access.key", S3_ACCESS_KEY) \
            .config("spark.hadoop.fs.s3a.secret.key", S3_SECRET_KEY) \
            .config("spark.hadoop.fs.s3a.path.style.access", "true") \
            .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem") \
            .config("spark.hadoop.fs.s3a.aws.credentials.provider", "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider") \
            .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false") \
            .getOrCreate()
        spark.sparkContext.setLogLevel("ERROR")
        verbose_output(f"{Background_colors.GREEN} Create Spark Session Successfully")
    except Exception as e:
        verbose_output(f"{Background_colors.RED} Couldn't create the spark session: {e}")
        sys.exit(1)
    return spark

def connect_to_kafka(spark_conn: SparkSession) -> Optional[DataFrame]:
    try:
        spark_df = spark_conn.readStream \
            .format("kafka") \
            .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP_SERVERS) \
            .option("subscribe", "paysim-transactions") \
            .option("startingOffsets", "earliest") \
            .load()
        verbose_output(f"{Background_colors.GREEN} Connect to Kafka successfully")
    except Exception as e:
        verbose_output(f"{Background_colors.RED} Couldn't connect to Kafka: {e}")
        sys.exit(1)
    return spark_df

def get_raw_data(raw_df: DataFrame) -> DataFrame:
    try:
        # Only take the value column from Kafka and cast it to a string
        final_df = raw_df.selectExpr("CAST(value AS STRING) as raw_csv_data")
        
        verbose_output(f"{Background_colors.GREEN} Raw data extracted (No parsing)")
        return final_df
    except Exception as e:
        verbose_output(f"{Background_colors.RED} Couldn't extract raw data: {e}")
        sys.exit(1)

def display_data(df: DataFrame):
    return df.writeStream \
        .format("console") \
        .outputMode("append") \
        .option("truncate", "false") \
        .start()

def write_to_s3(df: DataFrame, bucket_name: str, checkpoint_path: str):
    return df.writeStream \
        .format("parquet") \
        .outputMode("append") \
        .trigger(processingTime='1 minute') \
        .option("checkpointLocation", checkpoint_path) \
        .option("path", f"s3a://{bucket_name}/data") \
        .start()

def main():
    spark = create_spark_session()
    raw_df = connect_to_kafka(spark)

    # Parse CSV into separate columns
    parsed_df = raw_df.selectExpr("CAST(value AS STRING) as raw_value") \
        .withColumn("cols", split(col("raw_value"), ",")) \
        .withColumn("step", col("cols").getItem(0).cast(IntegerType())) \
        .withColumn("type", col("cols").getItem(1)) \
        .withColumn("amount", col("cols").getItem(2).cast(FloatType())) \
        .withColumn("nameOrig", col("cols").getItem(3)) \
        .withColumn("oldbalanceOrg", col("cols").getItem(4).cast(FloatType())) \
        .withColumn("newbalanceOrig", col("cols").getItem(5).cast(FloatType())) \
        .withColumn("nameDest", col("cols").getItem(6)) \
        .withColumn("oldbalanceDest", col("cols").getItem(7).cast(FloatType())) \
        .withColumn("newbalanceDest", col("cols").getItem(8).cast(FloatType())) \
        .withColumn("isFraud", col("cols").getItem(9).cast(IntegerType())) \
        .withColumn("isFlaggedFraud", col("cols").getItem(10).cast(IntegerType())) \
        .drop("raw_value", "cols") \
        .filter(col("step").isNotNull())

    verbose_output(f"{Background_colors.BLUE} Data is streaming via foreachBatch...")

    # Use foreachBatch to process ML + write to S3 + write to ClickHouse at the same time
    query = parsed_df.writeStream \
        .foreachBatch(process_batch) \
        .trigger(processingTime='1 minute') \
        .option("checkpointLocation", CHECKPOINT_PATH) \
        .start()

    query.awaitTermination()

if __name__ == "__main__":
    main()
