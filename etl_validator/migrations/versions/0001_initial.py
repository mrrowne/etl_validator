"""initial schema

Revision ID: 0001
Revises:
Create Date: 2025-01-01 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pipeline_runs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("dataset_name", sa.String(255), nullable=False),
        sa.Column("source_path", sa.String(500), nullable=False),
        sa.Column(
            "status",
            sa.Enum("running", "success", "failed", "partial", name="pipelinestatus"),
            default="running",
        ),
        sa.Column("total_rows", sa.Integer),
        sa.Column("processed_rows", sa.Integer),
        sa.Column("anomaly_count", sa.Integer, default=0),
        sa.Column("quality_score", sa.Float),
        sa.Column("started_at", sa.DateTime, server_default=sa.text("NOW()")),
        sa.Column("finished_at", sa.DateTime),
        sa.Column("column_stats", sa.JSON),
        sa.Column("error_message", sa.Text),
    )

    op.create_table(
        "anomalies",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("pipeline_run_id", sa.Integer, sa.ForeignKey("pipeline_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("column_name", sa.String(255), nullable=False),
        sa.Column("anomaly_type", sa.String(100), nullable=False),
        sa.Column(
            "category",
            sa.Enum("schema_error", "outlier", "missing_data", "business_rule_violation",
                    "format_error", "duplicate", "unknown", name="anomalycategory"),
            default="unknown",
        ),
        sa.Column(
            "severity",
            sa.Enum("low", "medium", "high", "critical", name="anomalyseverity"),
            default="medium",
        ),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("affected_rows", sa.Integer),
        sa.Column("sample_values", sa.JSON),
        sa.Column("llm_explanation", sa.Text),
        sa.Column("llm_classified", sa.Boolean, default=False),
        sa.Column("detected_at", sa.DateTime, server_default=sa.text("NOW()")),
    )
    op.create_index("ix_anomalies_pipeline_run_id", "anomalies", ["pipeline_run_id"])

    op.create_table(
        "transformation_suggestions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("pipeline_run_id", sa.Integer, sa.ForeignKey("pipeline_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("anomaly_id", sa.Integer, sa.ForeignKey("anomalies.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("pandas_code", sa.Text, nullable=False),
        sa.Column("priority", sa.Integer, default=5),
        sa.Column("applied", sa.Boolean, default=False),
        sa.Column("created_at", sa.DateTime, server_default=sa.text("NOW()")),
    )


def downgrade() -> None:
    op.drop_table("transformation_suggestions")
    op.drop_table("anomalies")
    op.drop_table("pipeline_runs")
    op.execute("DROP TYPE IF EXISTS pipelinestatus")
    op.execute("DROP TYPE IF EXISTS anomalycategory")
    op.execute("DROP TYPE IF EXISTS anomalyseverity")
