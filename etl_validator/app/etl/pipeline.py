from sqlalchemy.ext.asyncio import AsyncSession
from app.etl.extractor import DataExtractor
from app.etl.transformer import DataTransformer
from app.etl.quality_checker import QualityChecker
from app.etl.loader import DataLoader
from app.llm.agent import LLMAgent
from app.models.pipeline import PipelineRun, PipelineStatus
from app.core.logger import get_logger

logger = get_logger(__name__)


class PipelineOrchestrator:
    def __init__(self):
        self.extractor = DataExtractor()
        self.transformer = DataTransformer()
        self.checker = QualityChecker()
        self.loader = DataLoader()
        self.agent = LLMAgent()

    async def run(
        self, session: AsyncSession, source: str, dataset_name: str
    ) -> PipelineRun:
        run = await self.loader.create_run(session, dataset_name, source)

        try:
            logger.info("▶ extract", run_id=run.id, source=source)
            df_raw = self.extractor.extract(source)

            logger.info("▶ transform", run_id=run.id)
            df = self.transformer.transform(df_raw)

            logger.info("▶ quality check", run_id=run.id)
            anomalies, stats, quality_score = self.checker.check(df)

            logger.info("▶ LLM classification", run_id=run.id, anomaly_count=len(anomalies))
            llm_results = await self.agent.analyze_anomalies(anomalies)

            logger.info("▶ load results", run_id=run.id)
            run = await self.loader.save_results(
                session=session,
                run=run,
                total_rows=len(df_raw),
                processed_rows=len(df),
                column_stats=stats,
                anomalies=anomalies,
                quality_score=quality_score,
                llm_results=llm_results,
                status=PipelineStatus.success
                if quality_score >= 70
                else PipelineStatus.partial,
            )
            logger.info("✓ пайплайн завершён", run_id=run.id, score=quality_score)

        except Exception as exc:
            logger.exception("✗ пайплайн упал", run_id=run.id, error=str(exc))
            run = await self.loader.mark_failed(session, run, str(exc))

        return run
