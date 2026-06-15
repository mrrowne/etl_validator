from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel, Field
from app.models.pipeline import PipelineStatus, AnomalyCategory, AnomalySeverity


class PipelineRunRequest(BaseModel):
    source: str = Field(..., description="Путь к файлу или URL источника")
    dataset_name: str = Field(..., description="Название датасета")
    options: dict[str, Any] = Field(default_factory=dict)


class AnomalyOut(BaseModel):
    id: int
    column_name: str
    anomaly_type: str
    category: AnomalyCategory
    severity: AnomalySeverity
    description: str
    affected_rows: Optional[int]
    sample_values: Optional[dict]
    llm_explanation: Optional[str]
    llm_classified: bool
    detected_at: datetime

    model_config = {"from_attributes": True}


class TransformationOut(BaseModel):
    id: int
    anomaly_id: Optional[int]
    title: str
    description: str
    pandas_code: str
    priority: int
    applied: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class PipelineRunOut(BaseModel):
    id: int
    dataset_name: str
    source_path: str
    status: PipelineStatus
    total_rows: Optional[int]
    processed_rows: Optional[int]
    anomaly_count: int
    quality_score: Optional[float]
    started_at: datetime
    finished_at: Optional[datetime]
    column_stats: Optional[dict]
    error_message: Optional[str]
    anomalies: list[AnomalyOut] = []
    transformations: list[TransformationOut] = []

    model_config = {"from_attributes": True}


class PipelineRunSummary(BaseModel):
    id: int
    dataset_name: str
    status: PipelineStatus
    total_rows: Optional[int]
    anomaly_count: int
    quality_score: Optional[float]
    started_at: datetime
    finished_at: Optional[datetime]

    model_config = {"from_attributes": True}


class QualityReport(BaseModel):
    pipeline_run_id: int
    dataset_name: str
    quality_score: float
    total_rows: int
    anomaly_count: int
    anomalies_by_category: dict[str, int]
    anomalies_by_severity: dict[str, int]
    top_problematic_columns: list[str]
    transformations_count: int
    summary: str
