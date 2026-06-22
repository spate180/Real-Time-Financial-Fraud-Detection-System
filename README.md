# 🏦 PaySim Real-Time Fraud Detection Pipeline

A real-time financial fraud detection system combining **Apache Spark Streaming**, **XGBoost**, **ClickHouse**, and a **Streamlit Dashboard**.

## 📐 System Architecture

```
PaySim (Java) → Kafka → Spark Streaming (XGBoost) → S3 (LocalStack)
                                                   → ClickHouse (model_metrics)
                                                         ↓
                                                  Streamlit Dashboard
```

---

## 🛠️ Prerequisites

### 1. Install Java (required for PaySim)
PaySim is a Java application and requires **Java 11** or higher.

```bash
# Ubuntu/WSL
sudo apt update
sudo apt install -y openjdk-11-jdk

# Verify installation
java -version
```

### 2. Install Maven (to build PaySim)
```bash
sudo apt install -y maven

# Verify installation
mvn -version
```

### 3. Install AWS CLI (to interact with LocalStack)
```bash
# Install
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
sudo ./aws/install

# Configure with dummy credentials for LocalStack
aws configure
# AWS Access Key ID: test
# AWS Secret Access Key: test
# Default region name: us-east-1
# Default output format: json
```

### 4. Install Docker & Docker Compose
- **Windows:** Install [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- **Ubuntu/WSL:** Follow the guide at [docs.docker.com](https://docs.docker.com/engine/install/ubuntu/)

```bash
# Verify installation
docker --version
docker compose version
```

### 5. Set Up Python Environment (for model training)
```bash
cd ~/paysim_project

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## 🚀 Running the System

### Step 1: Build PaySim

PaySim is a financial transaction simulator written in Java. Clone and build it from source:

```bash
cd ~/paysim_project

# Clone the PaySim repository (if not already done)
git clone https://github.com/spate180/Real-Time-Financial-Fraud-Detection-System.git PaySim

# Build
cd PaySim
mvn clean package -DskipTests
cd ..
```

### Step 2: Start Docker Compose

Start the entire system (Kafka, Zookeeper, Spark, ClickHouse, LocalStack, Streamlit):

```bash
# Remove old checkpoints (required on every restart)
rm -rf ~/paysim_project/checkpoints/

# Build and start all services
docker compose up -d --build

# Check the status of all containers
docker compose ps
```

> ⚠️ **Note:** The first run may take 5–10 minutes to pull all Docker images.

### Step 3: Create an S3 Bucket in LocalStack

LocalStack emulates AWS S3. You must create the bucket before Spark can write data to it:

```bash
# Create the bucket
aws --endpoint-url=http://localhost:4566 s3 mb s3://paysim-transactions

# Verify the bucket was created
aws --endpoint-url=http://localhost:4566 s3 ls
```

Expected output:
```
2026-01-01 00:00:00 paysim-transactions
```

### Step 4: Run PaySim to Generate Data into Kafka

PaySim simulates financial transactions and streams them into a Kafka topic.

```bash
cd ~/paysim_project/PaySim

# Run PaySim in the background
java -jar target/paysim-*.jar &

# Or use the provided script
cd ~/paysim_project
./Scripts/run_paysim.sh
```

> 💡 **Note:** PaySim will automatically create the Kafka topic on first run.

### Step 5: Restart Spark (if needed)

If Spark started before PaySim and threw an `UnknownTopicOrPartitionException`, restart it:

```bash
docker compose restart paysim-spark
```

### Step 6: Verify the System is Running

```bash
# Follow Spark logs — you should see BATCH lines
docker logs -f paysim-spark | grep -E "BATCH|ERROR|Model"

# Expected output:
# [INFO] Model loaded successfully
# >>> BATCH 1 | Latency: 120.45ms | Capture Rate: 100.00%
```

### Step 7: Access the Dashboard

Open your browser and navigate to: **http://localhost:8501**

---

## 🔍 Inspecting Data in ClickHouse

Connect to the ClickHouse client to inspect data directly:

```bash
# Open ClickHouse client
docker exec -it clickhouse clickhouse-client --database paysim_db

# Count raw transactions
SELECT count() FROM transactions_s3;

# View the latest ML model metrics
SELECT * FROM model_metrics ORDER BY timestamp DESC LIMIT 10;

# Count rows in the dbt-processed feature table
SELECT count() FROM mart_train_features;
```

---

## 🔄 Retraining the XGBoost Model

When you want to improve the model or incorporate new data:

```bash
# Step 1: Ensure dbt has run and mart_train_features has data
cd ~/paysim_project/transaction_analytics
dbt run

# Step 2: Retrain the model
cd ~/paysim_project
source .venv/bin/activate
python model/train_xgboost.py

# Step 3: Copy the new model into the Spark directory
cp model/fraud_xgboost.pkl Spark/fraud_xgboost.pkl

# Step 4: Rebuild and restart Spark to use the new model
docker compose build --no-cache paysim-spark
docker compose restart paysim-spark
```

---

## 🗂️ Project Structure

```
paysim_project/
├── app/                        # Streamlit Dashboard
│   ├── app.py
│   ├── Dockerfile
│   └── requirements.txt
├── Spark/                      # Spark Streaming Job
│   ├── run_spark.py
│   ├── fraud_xgboost.pkl       # Model artifact (generated after training)
│   └── Dockerfile
├── model/                      # ML Training Script
│   └── train_xgboost.py
├── transaction_analytics/      # dbt Models
│   └── models/
│       ├── staging/
│       └── marts/
├── Scripts/                    # Utility Scripts
│   ├── run_paysim.sh
│   ├── test_clickhouse_insert.py
│   └── test_ml_pipeline.py
├── docker-compose.yml
└── requirements.txt
```

---

## ⚙️ Key Environment Variables

| Variable | Default Value | Description |
|---|---|---|
| `CLICKHOUSE_HOST` | `clickhouse` | ClickHouse container hostname |
| `CLICKHOUSE_PORT` | `8123` | ClickHouse HTTP port |
| `CLICKHOUSE_USER` | `default` | ClickHouse username |
| `CLICKHOUSE_PASSWORD` | `123456` | ClickHouse password |
| `CLICKHOUSE_DATABASE` | `paysim_db` | Target ClickHouse database |
| `KAFKA_BOOTSTRAP_SERVERS` | `kafka:9092` | Kafka broker address |
| `S3_ENDPOINT` | `http://localstack:4566` | LocalStack S3 endpoint |

---

## 🐛 Troubleshooting

### Spark throws `UnknownTopicOrPartitionException`
→ PaySim has not been started yet. Run PaySim first (Step 4), then restart Spark (Step 5).

### The `model_metrics` table has no data
→ Check that the model file exists inside the container:
```bash
docker exec paysim-spark ls /app/fraud_xgboost.pkl
```
If the file is missing, copy it to the `Spark/` directory and rebuild the image.

### ClickHouse queries are slow
→ Too many small Parquet files have accumulated in S3. Run dbt to materialize data into a fast MergeTree table:
```bash
cd transaction_analytics && dbt run
```
Alternatively, increase the Spark batch interval in `run_spark.py`:
```python
.trigger(processingTime='1 minute')
```

### Streamlit dashboard is not loading
→ Check if the container is running and healthy:
```bash
docker compose ps streamlit
docker logs streamlit
```
