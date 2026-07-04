"""Failure alerting: POST a JSON payload to a webhook (Slack-style stub).

Enabled by setting ALERT_WEBHOOK_URL; failures to deliver are logged and
swallowed so alerting can never break the pipeline itself.
"""
import json
import logging
import os
import urllib.request

logger = logging.getLogger(__name__)


def send_failure_alert(dataset_id: str, run_id: str, error: str) -> None:
    webhook_url = os.environ.get("ALERT_WEBHOOK_URL", "").strip()
    if not webhook_url:
        return

    payload = {
        "event": "pipeline.run.failed",
        "dag_id": "dataset_ingestion",
        "dataset_id": dataset_id,
        "run_id": run_id,
        "error": error[:500],
        "text": f"DataFlow pipeline failed for dataset {dataset_id}: {error[:200]}",
    }
    try:
        request = urllib.request.Request(
            webhook_url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            logger.info("failure alert delivered (%s)", response.status)
    except Exception:
        logger.warning("failure alert could not be delivered", exc_info=True)
