from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from app.core.database import get_db
from app.models.pipeline import PipelineRun, Anomaly, AnomalyCategory, AnomalySeverity
from app.schemas.pipeline import (
    PipelineRunRequest, PipelineRunOut, PipelineRunSummary, QualityReport
)
from app.etl.pipeline import PipelineOrchestrator
from app.core.logger import get_logger

router = APIRouter(prefix="/api/v1/pipeline", tags=["pipeline"])
logger = get_logger(__name__)


@router.post("/run", response_model=PipelineRunOut, status_code=201)
async def run_pipeline(
    payload: PipelineRunRequest,
    db: AsyncSession = Depends(get_db),
):
    orchestrator = PipelineOrchestrator()
    run = await orchestrator.run(db, source=payload.source, dataset_name=payload.dataset_name)
    result = await db.get(PipelineRun, run.id)
    await db.refresh(result, ["anomalies", "transformations"])
    return result


@router.get("/runs", response_model=list[PipelineRunSummary])
async def list_runs(
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(PipelineRun)
        .order_by(desc(PipelineRun.started_at))
        .limit(limit)
        .offset(offset)
    )
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/runs/{run_id}", response_model=PipelineRunOut)
async def get_run(run_id: int, db: AsyncSession = Depends(get_db)):
    run = await db.get(PipelineRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Прогон не найден")
    await db.refresh(run, ["anomalies", "transformations"])
    return run


@router.get("/runs/{run_id}/report", response_model=QualityReport)
async def get_quality_report(run_id: int, db: AsyncSession = Depends(get_db)):
    run = await db.get(PipelineRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Прогон не найден")
    await db.refresh(run, ["anomalies", "transformations"])

    by_category: dict[str, int] = {}
    by_severity: dict[str, int] = {}
    col_counts: dict[str, int] = {}

    for a in run.anomalies:
        by_category[a.category.value] = by_category.get(a.category.value, 0) + 1
        by_severity[a.severity.value] = by_severity.get(a.severity.value, 0) + 1
        col_counts[a.column_name] = col_counts.get(a.column_name, 0) + 1

    top_cols = sorted(col_counts, key=col_counts.get, reverse=True)[:5]
    score = run.quality_score or 0.0
    grade = "отличное" if score >= 90 else "хорошее" if score >= 70 else "удовлетворительное" if score >= 50 else "плохое"

    return QualityReport(
        pipeline_run_id=run.id,
        dataset_name=run.dataset_name,
        quality_score=score,
        total_rows=run.total_rows or 0,
        anomaly_count=run.anomaly_count,
        anomalies_by_category=by_category,
        anomalies_by_severity=by_severity,
        top_problematic_columns=top_cols,
        transformations_count=len(run.transformations),
        summary=(
            f"Датасет «{run.dataset_name}»: {grade} качество ({score:.1f}/100). "
            f"Обработано {run.total_rows} строк, найдено {run.anomaly_count} аномалий, "
            f"предложено {len(run.transformations)} трансформаций."
        ),
    )


@router.delete("/runs/{run_id}", status_code=204)
async def delete_run(run_id: int, db: AsyncSession = Depends(get_db)):
    run = await db.get(PipelineRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Прогон не найден")
    await db.delete(run)
