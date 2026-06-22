#!/bin/bash
echo "=================================="
echo "    Create S3 Bucket: paysim-transactions"
echo "=================================="

BUCKET_NAME="paysim-transactions"

# Check if awslocal is installed
if ! command -v awslocal &> /dev/null
then
    echo "ERROR: 'awslocal' command not found. Please activate the virtual environment (source .venv/bin/activate)."
    exit 1
fi

# Check and create bucket
echo "Checking s3://$BUCKET_NAME..."
if awslocal s3 ls "s3://$BUCKET_NAME" > /dev/null 2>&1; then
    echo "Bucket s3://$BUCKET_NAME is existing."
else
    echo "Creating bucket s3://$BUCKET_NAME..."
    awslocal s3 mb "s3://$BUCKET_NAME"
    if [ $? -eq 0 ]; then
        echo "Bucket created successfully!"
    else
        echo "ERROR: Could not create bucket. Is LocalStack running?"
        exit 1
    fi
fi

# List current buckets to confirm
echo "----------------------------------"
echo "Current S3 Buckets:"
awslocal s3 ls
echo "=================================="