from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.pipeline import (
    PipelineRun, Anomaly, TransformationSuggestion,
    PipelineStatus, AnomalyCategory, AnomalySeverity
)
from app.etl.quality_checker import DetectedAnomaly
from app.llm.schemas import LLMAnalysisResult
from app.core.logger import get_logger

logger = get_logger(__name__)


class DataLoader:
    async def create_run(
        self, session: AsyncSession, dataset_name: str, source_path: str
    ) -> PipelineRun:
        run = PipelineRun(
            dataset_name=dataset_name,
            source_path=source_path,
            status=PipelineStatus.running,
        )
        session.add(run)
        await session.flush()
        logger.info("создан прогон пайплайна", run_id=run.id)
        return run

    async def save_results(
        self,
        session: AsyncSession,
        run: PipelineRun,
        total_rows: int,
        processed_rows: int,
        column_stats: dict,
        anomalies: list[DetectedAnomaly],
        quality_score: float,
        llm_results: list[LLMAnalysisResult],
        status: PipelineStatus = PipelineStatus.success,
        error_message: str | None = None,
    ) -> PipelineRun:
        llm_map: dict[tuple[str, str], LLMAnalysisResult] = {
            (r.column_name, r.anomaly_type): r for r in llm_results
        }

        severity_map = {
            "low": AnomalySeverity.low,
            "medium": AnomalySeverity.medium,
            "high": AnomalySeverity.high,
            "critical": AnomalySeverity.critical,
        }

        db_anomalies = []
        for a in anomalies:
            llm = llm_map.get((a.column_name, a.anomaly_type))
            category = AnomalyCategory.unknown
            if llm and llm.category:
                try:
                    category = AnomalyCategory(llm.category)
                except ValueError:
                    pass

            db_anomaly = Anomaly(
                pipeline_run_id=run.id,
                column_name=a.column_name,
                anomaly_type=a.anomaly_type,
                category=category,
                severity=severity_map.get(a.severity_hint, AnomalySeverity.medium),
                description=a.description,
                affected_rows=a.affected_rows,
                sample_values=a.sample_values,
                llm_explanation=llm.explanation if llm else None,
                llm_classified=llm is not None,
            )
            session.add(db_anomaly)
            db_anomalies.append(db_anomaly)

        await session.flush()

        for llm in llm_results:
            for suggestion in llm.suggestions:
                db_suggestion = TransformationSuggestion(
                    pipeline_run_id=run.id,
                    title=suggestion.get("title", "Трансформация"),
                    description=suggestion.get("description", ""),
                    pandas_code=suggestion.get("pandas_code", ""),
                    priority=suggestion.get("priority", 5),
                )
                session.add(db_suggestion)

        run.status = status
        run.total_rows = total_rows
        run.processed_rows = processed_rows
        run.anomaly_count = len(anomalies)
        run.quality_score = quality_score
        run.column_stats = column_stats
        run.finished_at = datetime.utcnow()
        run.error_message = error_message

        await session.flush()
        logger.info("результаты сохранены", run_id=run.id, status=status.value)
        return run

    async def mark_failed(
        self, session: AsyncSession, run: PipelineRun, error_message: str
    ) -> PipelineRun:
        run.status = PipelineStatus.failed
        run.finished_at = datetime.utcnow()
        run.error_message = error_message
        await session.flush()
        return run
