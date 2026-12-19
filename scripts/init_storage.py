"""Create the documents bucket (idempotent). Retries while the object store starts."""

import os
import sys
import time

import boto3
from botocore.exceptions import ClientError, EndpointConnectionError

bucket = os.getenv("DOCS_BUCKET", "documents")
s3 = boto3.client(
    "s3",
    endpoint_url=os.getenv("S3_ENDPOINT", "http://minio:9000"),
    aws_access_key_id=os.getenv("S3_ACCESS_KEY") or None,
    aws_secret_access_key=os.getenv("S3_SECRET_KEY") or None,
    region_name=os.getenv("AWS_REGION", "us-east-1"),
)

for attempt in range(30):
    try:
        try:
            s3.head_bucket(Bucket=bucket)
            print(f"bucket {bucket} exists")
        except ClientError as exc:
            if exc.response["Error"]["Code"] not in ("404", "NoSuchBucket"):
                raise
            s3.create_bucket(Bucket=bucket)
            print(f"created bucket {bucket}")
        sys.exit(0)
    except (EndpointConnectionError, ClientError) as exc:
        print(f"object store not ready ({exc}); retry {attempt + 1}/30")
        time.sleep(2)
sys.exit(1)
