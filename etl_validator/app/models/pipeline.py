from datetime import datetime
from typing import Optional
from sqlalchemy import (
    String, Integer, Float, Boolean, DateTime, Text, JSON,
    ForeignKey, Enum as SAEnum
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum
from app.core.database import Base


class PipelineStatus(str, enum.Enum):
    running = "running"
    success = "success"
    failed = "failed"
    partial = "partial"


class AnomalyCategory(str, enum.Enum):
    schema_error = "schema_error"
    outlier = "outlier"
    missing_data = "missing_data"
    business_rule_violation = "business_rule_violation"
    format_error = "format_error"
    duplicate = "duplicate"
    unknown = "unknown"


class AnomalySeverity(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[PipelineStatus] = mapped_column(
        SAEnum(PipelineStatus), default=PipelineStatus.running
    )

    total_rows: Mapped[Optional[int]] = mapped_column(Integer)
    processed_rows: Mapped[Optional[int]] = mapped_column(Integer)
    anomaly_count: Mapped[int] = mapped_column(Integer, default=0)
    quality_score: Mapped[Optional[float]] = mapped_column(Float)

    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    column_stats: Mapped[Optional[dict]] = mapped_column(JSON)
    error_message: Mapped[Optional[str]] = mapped_column(Text)

    anomalies: Mapped[list["Anomaly"]] = relationship(
        "Anomaly", back_populates="pipeline_run", cascade="all, delete-orphan"
    )
    transformations: Mapped[list["TransformationSuggestion"]] = relationship(
        "TransformationSuggestion", back_populates="pipeline_run", cascade="all, delete-orphan"
    )


class Anomaly(Base):
    __tablename__ = "anomalies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    pipeline_run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True
    )

    column_name: Mapped[str] = mapped_column(String(255), nullable=False)
    anomaly_type: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[AnomalyCategory] = mapped_column(
        SAEnum(AnomalyCategory), default=AnomalyCategory.unknown
    )
    severity: Mapped[AnomalySeverity] = mapped_column(
        SAEnum(AnomalySeverity), default=AnomalySeverity.medium
    )

    description: Mapped[str] = mapped_column(Text, nullable=False)
    affected_rows: Mapped[Optional[int]] = mapped_column(Integer)
    sample_values: Mapped[Optional[dict]] = mapped_column(JSON)

    llm_explanation: Mapped[Optional[str]] = mapped_column(Text)
    llm_classified: Mapped[bool] = mapped_column(Boolean, default=False)

    detected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    pipeline_run: Mapped["PipelineRun"] = relationship("PipelineRun", back_populates="anomalies")


class TransformationSuggestion(Base):
    __tablename__ = "transformation_suggestions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    pipeline_run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True
    )
    anomaly_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("anomalies.id", ondelete="SET NULL"), nullable=True
    )

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    pandas_code: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=5)

    applied: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    pipeline_run: Mapped["PipelineRun"] = relationship(
        "PipelineRun", back_populates="transformations"
    )
