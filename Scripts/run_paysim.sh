#!/bin/bash

PAYSIM_DIR="./PaySim"
PROP_FILE="$PAYSIM_DIR/PaySim.properties"

TOPIC=${1:-"paysim-transactions"}
BOOTSTRAP=${2:-"localhost:29092"}
DELAY=${3:-"72"}

echo "--- PaySim Kafka Configuration ---"
echo "Topic: $TOPIC"
echo "Server: $BOOTSTRAP"
echo "Delay: $DELAY ms"
echo "-----------------------------"

sed -i "s/^kafkaTopic=.*/kafkaTopic=$TOPIC/" $PROP_FILE
sed -i "s/^kafkaBootstrapServers=.*/kafkaBootstrapServers=$BOOTSTRAP/" $PROP_FILE
sed -i "s/^kafkaDelayMs=.*/kafkaDelayMs=$DELAY/" $PROP_FILE
cd $PAYSIM_DIR
mvn compile exec:java -Dexec.mainClass="org.paysim.paysim.PaySim"
