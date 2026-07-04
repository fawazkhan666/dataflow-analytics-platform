"""DataFlow ETL package — PySpark transformations + warehouse loading.

Used both by the Airflow DAG (imported directly, Spark in local mode by
default) and by `run_etl.py` for standalone spark-submit execution.
"""
