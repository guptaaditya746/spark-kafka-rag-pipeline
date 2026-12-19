# Spark runtime shared by spark-master, spark-worker and the Airflow driver.
# Python 3.11 everywhere: PySpark requires driver and executors on the same minor version.
FROM python:3.11-slim-trixie

ARG SPARK_VERSION=4.1.4
ARG HADOOP_VERSION=3.4.2
ARG AWS_SDK_V2_VERSION=2.29.52
ARG KAFKA_CLIENTS_VERSION=3.9.1
ARG COMMONS_POOL2_VERSION=2.12.1

RUN apt-get update \
 && apt-get install -y --no-install-recommends openjdk-21-jre-headless procps curl ca-certificates tini \
 && rm -rf /var/lib/apt/lists/*

# Optional corporate/proxy CA certificates (docker/certs/*.crt). Empty by default.
COPY docker/certs/ /usr/local/share/ca-certificates/extra/
RUN update-ca-certificates
ENV PIP_CERT=/etc/ssl/certs/ca-certificates.crt \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

COPY docker/spark/requirements.txt /tmp/requirements.txt
RUN pip install "pyspark==${SPARK_VERSION}" -r /tmp/requirements.txt

ENV SPARK_HOME=/usr/local/lib/python3.11/site-packages/pyspark \
    PYSPARK_PYTHON=python3 \
    PATH="/usr/local/lib/python3.11/site-packages/pyspark/bin:${PATH}"

# Connector jars baked in (no runtime Maven downloads): S3A + Kafka sink.
COPY docker/spark/fetch-jars.sh /tmp/fetch-jars.sh
RUN SPARK_VERSION=${SPARK_VERSION} HADOOP_VERSION=${HADOOP_VERSION} AWS_SDK_V2_VERSION=${AWS_SDK_V2_VERSION} \
    KAFKA_CLIENTS_VERSION=${KAFKA_CLIENTS_VERSION} COMMONS_POOL2_VERSION=${COMMONS_POOL2_VERSION} \
    sh /tmp/fetch-jars.sh "${SPARK_HOME}/jars"

COPY src /opt/platform/src
COPY spark_jobs /opt/platform/spark_jobs
ENV PYTHONPATH=/opt/platform/src

RUN useradd -m -u 1000 spark && mkdir -p /opt/spark-work && chown spark /opt/spark-work
USER spark
WORKDIR /opt/platform
ENTRYPOINT ["/usr/bin/tini", "--"]
