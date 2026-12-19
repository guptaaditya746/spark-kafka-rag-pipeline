#!/bin/sh
# Download the Spark connector jars (S3A + Kafka) into $1 (a Spark jars dir).
set -eu
J="$1"; M=https://repo1.maven.org/maven2
SPARK_VERSION=${SPARK_VERSION:-4.1.4}; HADOOP_VERSION=${HADOOP_VERSION:-3.4.2}
AWS_SDK_V2_VERSION=${AWS_SDK_V2_VERSION:-2.29.52}; KAFKA_CLIENTS_VERSION=${KAFKA_CLIENTS_VERSION:-3.9.1}
COMMONS_POOL2_VERSION=${COMMONS_POOL2_VERSION:-2.12.1}
for url in \
  $M/org/apache/hadoop/hadoop-aws/$HADOOP_VERSION/hadoop-aws-$HADOOP_VERSION.jar \
  $M/software/amazon/awssdk/bundle/$AWS_SDK_V2_VERSION/bundle-$AWS_SDK_V2_VERSION.jar \
  $M/org/apache/spark/spark-sql-kafka-0-10_2.13/$SPARK_VERSION/spark-sql-kafka-0-10_2.13-$SPARK_VERSION.jar \
  $M/org/apache/spark/spark-token-provider-kafka-0-10_2.13/$SPARK_VERSION/spark-token-provider-kafka-0-10_2.13-$SPARK_VERSION.jar \
  $M/org/apache/kafka/kafka-clients/$KAFKA_CLIENTS_VERSION/kafka-clients-$KAFKA_CLIENTS_VERSION.jar \
  $M/org/apache/commons/commons-pool2/$COMMONS_POOL2_VERSION/commons-pool2-$COMMONS_POOL2_VERSION.jar
do
  curl -fsSL -o "$J/$(basename "$url")" "$url"
done
