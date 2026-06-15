from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from app.core.database import get_db
from app.models.pipeline import PipelineRun, Anomaly, AnomalyCategory

router = APIRouter(tags=["dashboard"])
templates = Jinja2Templates(directory="dashboard")


@router.get("/", response_class=HTMLResponse)
async def dashboard_index(request: Request, db: AsyncSession = Depends(get_db)):
    stmt = select(PipelineRun).order_by(desc(PipelineRun.started_at)).limit(10)
    result = await db.execute(stmt)
    runs = result.scalars().all()

    total_runs = (await db.execute(func.count(PipelineRun.id).select())).scalar() or 0
    avg_score_row = await db.execute(func.avg(PipelineRun.quality_score).select())
    avg_score = round(avg_score_row.scalar() or 0, 1)

    cat_stmt = (
        select(Anomaly.category, func.count(Anomaly.id))
        .group_by(Anomaly.category)
    )
    cat_result = await db.execute(cat_stmt)
    categories = {str(row[0].value): row[1] for row in cat_result}

    return templates.TemplateResponse("index.html", {
        "request": request,
        "runs": runs,
        "total_runs": total_runs,
        "avg_score": avg_score,
        "categories": categories,
    })


@router.get("/run/{run_id}", response_class=HTMLResponse)
async def dashboard_run_detail(run_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    run = await db.get(PipelineRun, run_id)
    if not run:
        return HTMLResponse("<h1>Прогон не найден</h1>", status_code=404)
    await db.refresh(run, ["anomalies", "transformations"])
    return templates.TemplateResponse("run_detail.html", {
        "request": request,
        "run": run,
    })
