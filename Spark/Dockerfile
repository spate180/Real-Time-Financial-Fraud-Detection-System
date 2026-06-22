
FROM apache/spark:3.5.3-scala2.12-java17-python3-ubuntu

USER root

RUN apt-get update && apt-get install -y python3-pip --no-install-recommends \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY . /app/

RUN pip3 install --no-cache-dir colorama xgboost scikit-learn pandas requests pyarrow

RUN printf '#!/bin/bash\n\
echo "Starting Spark Streaming Job..."\n\
/opt/spark/bin/spark-submit \\\n\
    --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3,org.apache.hadoop:hadoop-aws:3.3.4,com.amazonaws:aws-java-sdk-bundle:1.12.262 \\\n\
    --conf "spark.driver.host=0.0.0.0" \\\n\
    /app/run_spark.py\n' > /app/entrypoint.sh && \
    chmod +x /app/entrypoint.sh

ENV PYSPARK_PYTHON=python3
ENV PYSPARK_DRIVER_PYTHON=python3

ENTRYPOINT ["/app/entrypoint.sh"]
