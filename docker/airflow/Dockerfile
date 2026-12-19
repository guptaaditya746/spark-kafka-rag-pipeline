# Airflow 3 + a PySpark driver (client mode against the standalone Spark cluster).
FROM apache/airflow:3.4.1-python3.11

ARG SPARK_VERSION=4.1.4

USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends openjdk-21-jre-headless procps curl \
 && rm -rf /var/lib/apt/lists/*
COPY docker/certs/ /usr/local/share/ca-certificates/extra/
RUN update-ca-certificates
ENV PIP_CERT=/etc/ssl/certs/ca-certificates.crt \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt

USER airflow
COPY docker/airflow/requirements.txt /tmp/requirements.txt
# The Spark provider depends on `pyspark-client` (Spark Connect only), which shares
# the `pyspark` import path and breaks classic spark-submit. Install the provider,
# drop the client, then (re)install the full PySpark distribution over it.
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r /tmp/requirements.txt \
 && pip uninstall -y pyspark-client \
 && pip install --no-cache-dir --force-reinstall --no-deps "pyspark==${SPARK_VERSION}" \
 && pip install --no-cache-dir "pyspark==${SPARK_VERSION}" \
 && python -c "from pyspark.sql import SparkSession; import pyspark; print('pyspark', pyspark.__version__)"

USER root
COPY docker/spark/fetch-jars.sh /tmp/fetch-jars.sh
RUN SPARK_VERSION=${SPARK_VERSION} sh /tmp/fetch-jars.sh /home/airflow/.local/lib/python3.11/site-packages/pyspark/jars

COPY --chown=airflow:root src /opt/platform/src
COPY --chown=airflow:root spark_jobs /opt/platform/spark_jobs
USER airflow
ENV PYTHONPATH=/opt/platform/src \
    PYSPARK_PYTHON=python3
