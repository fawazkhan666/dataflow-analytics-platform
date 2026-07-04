"""Standalone ETL entrypoint for spark-submit / manual runs.

Usage:
    python run_etl.py --dataset-id <uuid>     # process one dataset
    python run_etl.py --all-pending           # process every uploaded dataset
"""
import argparse
import logging
import sys

from dataflow_etl.config import EtlConfig
from dataflow_etl.pipeline import find_pending_datasets, process_dataset

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("run_etl")


def main() -> int:
    parser = argparse.ArgumentParser(description="DataFlow ETL job")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--dataset-id", help="Process a single dataset by ID")
    group.add_argument(
        "--all-pending", action="store_true", help="Process all uploaded datasets"
    )
    args = parser.parse_args()

    config = EtlConfig()
    dataset_ids = (
        [args.dataset_id] if args.dataset_id else find_pending_datasets(config)
    )
    if not dataset_ids:
        logger.info("no pending datasets")
        return 0

    failures = 0
    for dataset_id in dataset_ids:
        result = process_dataset(dataset_id, config, triggered_by="manual")
        logger.info("dataset %s -> %s", dataset_id, result)
        if result["status"] != "success":
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
