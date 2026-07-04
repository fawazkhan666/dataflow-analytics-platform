"""Pipeline monitoring: Airflow DAG status, runs, task logs, and manual triggers
surfaced through the platform API (proxied to Airflow's REST API)."""
from fastapi import APIRouter, Depends, Query

from app.api.deps import (
    get_airflow_client,
    get_audit_service,
    require_admin,
    require_any_role,
)
from app.models.user import User
from app.services.airflow_client import AirflowClient
from app.services.audit import AuditService

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


@router.get("/health")
async def airflow_health(
    airflow: AirflowClient = Depends(get_airflow_client),
    _: User = Depends(require_any_role),
) -> dict:
    return await airflow.health()


@router.get("/dags")
async def list_dags(
    airflow: AirflowClient = Depends(get_airflow_client),
    _: User = Depends(require_any_role),
) -> dict:
    return await airflow.list_dags()


@router.get("/dags/{dag_id}/runs")
async def list_dag_runs(
    dag_id: str,
    limit: int = Query(20, ge=1, le=100),
    airflow: AirflowClient = Depends(get_airflow_client),
    _: User = Depends(require_any_role),
) -> dict:
    return await airflow.list_dag_runs(dag_id, limit)


@router.get("/dags/{dag_id}/runs/{run_id}/tasks")
async def list_task_instances(
    dag_id: str,
    run_id: str,
    airflow: AirflowClient = Depends(get_airflow_client),
    _: User = Depends(require_any_role),
) -> dict:
    return await airflow.list_task_instances(dag_id, run_id)


@router.get("/dags/{dag_id}/runs/{run_id}/tasks/{task_id}/logs")
async def get_task_log(
    dag_id: str,
    run_id: str,
    task_id: str,
    try_number: int = Query(1, ge=1, le=10),
    map_index: int = Query(-1, ge=-1),
    airflow: AirflowClient = Depends(get_airflow_client),
    _: User = Depends(require_any_role),
) -> dict:
    log = await airflow.get_task_log(dag_id, run_id, task_id, try_number, map_index)
    return {"log": log}


@router.post("/dags/{dag_id}/trigger")
async def trigger_dag(
    dag_id: str,
    airflow: AirflowClient = Depends(get_airflow_client),
    audit: AuditService = Depends(get_audit_service),
    user: User = Depends(require_admin),  # manual triggers are admin-only
) -> dict:
    result = await airflow.trigger_dag(dag_id)
    await audit.log(
        user, "pipeline.trigger", "dag", dag_id, {"dag_run_id": result.get("dag_run_id")}
    )
    return result
