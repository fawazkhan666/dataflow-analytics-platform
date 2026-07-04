"""Thin async client for the Airflow 2.x stable REST API (pipeline monitoring)."""
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.exceptions import DomainError

logger = get_logger(__name__)


class AirflowUnavailableError(DomainError):
    """Airflow REST API could not be reached or returned an error."""


class AirflowClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.airflow_base_url.rstrip("/")
        self.auth = (settings.airflow_api_user, settings.airflow_api_password)

    async def _request(
        self,
        method: str,
        path: str,
        params: dict | None = None,
        json: dict | None = None,
        raw_text: bool = False,
    ) -> Any:
        url = f"{self.base_url}/api/v1{path}"
        try:
            async with httpx.AsyncClient(auth=self.auth, timeout=15.0) as client:
                response = await client.request(method, url, params=params, json=json)
        except httpx.HTTPError as exc:
            logger.warning("airflow_unreachable", url=url, error=str(exc))
            raise AirflowUnavailableError(
                "Airflow API is unreachable — is the webserver healthy?"
            ) from exc

        if response.status_code >= 400:
            logger.warning(
                "airflow_api_error", url=url, status=response.status_code
            )
            raise AirflowUnavailableError(
                f"Airflow API returned {response.status_code}"
            )
        return response.text if raw_text else response.json()

    async def health(self) -> dict:
        return await self._request("GET", "/health")

    async def list_dags(self) -> dict:
        return await self._request(
            "GET", "/dags", params={"limit": 50, "only_active": True}
        )

    async def list_dag_runs(self, dag_id: str, limit: int = 20) -> dict:
        return await self._request(
            "GET",
            f"/dags/{dag_id}/dagRuns",
            params={"limit": limit, "order_by": "-execution_date"},
        )

    async def list_task_instances(self, dag_id: str, run_id: str) -> dict:
        return await self._request(
            "GET", f"/dags/{dag_id}/dagRuns/{run_id}/taskInstances"
        )

    async def get_task_log(
        self, dag_id: str, run_id: str, task_id: str, try_number: int, map_index: int = -1
    ) -> str:
        return await self._request(
            "GET",
            f"/dags/{dag_id}/dagRuns/{run_id}/taskInstances/{task_id}/logs/{try_number}",
            params={"full_content": True, "map_index": map_index},
            raw_text=True,
        )

    async def trigger_dag(self, dag_id: str) -> dict:
        return await self._request("POST", f"/dags/{dag_id}/dagRuns", json={"conf": {}})
