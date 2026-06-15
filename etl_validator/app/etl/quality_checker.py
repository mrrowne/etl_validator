import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import Any
from app.core.config import get_settings
from app.core.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()


@dataclass
class DetectedAnomaly:
    column_name: str
    anomaly_type: str
    description: str
    affected_rows: int = 0
    sample_values: dict[str, Any] = field(default_factory=dict)
    severity_hint: str = "medium"


class QualityChecker:
    def __init__(self):
        self.z_threshold = settings.anomaly_zscore_threshold
        self.missing_threshold = settings.missing_data_threshold

    def check(self, df: pd.DataFrame) -> tuple[list[DetectedAnomaly], dict, float]:
        anomalies: list[DetectedAnomaly] = []
        stats = self._compute_stats(df)

        anomalies.extend(self._check_missing(df))
        anomalies.extend(self._check_duplicates(df))
        anomalies.extend(self._check_outliers(df))
        anomalies.extend(self._check_types(df))
        anomalies.extend(self._check_formats(df))

        quality_score = self._compute_quality_score(df, anomalies)
        logger.info("проверка качества завершена", anomaly_count=len(anomalies), score=quality_score)
        return anomalies, stats, quality_score

    def _check_missing(self, df: pd.DataFrame) -> list[DetectedAnomaly]:
        result = []
        for col in df.columns:
            null_count = df[col].isna().sum()
            ratio = null_count / len(df)
            if ratio > 0:
                severity = "low"
                if ratio > 0.5:
                    severity = "critical"
                elif ratio > 0.2:
                    severity = "high"
                elif ratio > self.missing_threshold:
                    severity = "medium"

                result.append(DetectedAnomaly(
                    column_name=col,
                    anomaly_type="missing_values",
                    description=f"Обнаружено {null_count} пропущенных значений ({ratio:.1%})",
                    affected_rows=int(null_count),
                    sample_values={"null_count": int(null_count), "null_ratio": round(ratio, 4)},
                    severity_hint=severity,
                ))
        return result

    def _check_duplicates(self, df: pd.DataFrame) -> list[DetectedAnomaly]:
        dup_count = df.duplicated().sum()
        if dup_count > 0:
            ratio = dup_count / len(df)
            return [DetectedAnomaly(
                column_name="__all__",
                anomaly_type="duplicate_rows",
                description=f"Найдено {dup_count} дублирующихся строк ({ratio:.1%})",
                affected_rows=int(dup_count),
                sample_values={"duplicate_count": int(dup_count), "ratio": round(ratio, 4)},
                severity_hint="high" if ratio > 0.1 else "medium",
            )]
        return []

    def _check_outliers(self, df: pd.DataFrame) -> list[DetectedAnomaly]:
        result = []
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            series = df[col].dropna()
            if len(series) < 10:
                continue
            mean, std = series.mean(), series.std()
            if std == 0:
                continue
            z_scores = np.abs((series - mean) / std)
            outlier_mask = z_scores > self.z_threshold
            outlier_count = int(outlier_mask.sum())
            if outlier_count > 0:
                outlier_vals = series[outlier_mask].tolist()[:5]
                result.append(DetectedAnomaly(
                    column_name=col,
                    anomaly_type="statistical_outlier",
                    description=(
                        f"Найдено {outlier_count} выбросов в колонке «{col}» "
                        f"(|z| > {self.z_threshold}). Диапазон: [{series.min():.2f}, {series.max():.2f}]"
                    ),
                    affected_rows=outlier_count,
                    sample_values={
                        "outlier_values": [round(v, 4) for v in outlier_vals],
                        "mean": round(mean, 4),
                        "std": round(std, 4),
                        "max_z": round(float(z_scores.max()), 2),
                    },
                    severity_hint="medium" if outlier_count < 5 else "high",
                ))
        return result

    def _check_types(self, df: pd.DataFrame) -> list[DetectedAnomaly]:
        result = []
        for col in df.select_dtypes(include="object").columns:
            series = df[col].dropna()
            if len(series) == 0:
                continue
            numeric_convertible = pd.to_numeric(series, errors="coerce").notna().sum()
            if 0 < numeric_convertible < len(series):
                mixed_count = len(series) - numeric_convertible
                result.append(DetectedAnomaly(
                    column_name=col,
                    anomaly_type="mixed_types",
                    description=(
                        f"Колонка «{col}» содержит смешанные типы: "
                        f"{numeric_convertible} числовых и {mixed_count} нечисловых значений"
                    ),
                    affected_rows=int(mixed_count),
                    sample_values={
                        "numeric_count": int(numeric_convertible),
                        "non_numeric_count": int(mixed_count),
                        "sample_non_numeric": series[
                            pd.to_numeric(series, errors="coerce").isna()
                        ].head(3).tolist(),
                    },
                    severity_hint="medium",
                ))
        return result

    def _check_formats(self, df: pd.DataFrame) -> list[DetectedAnomaly]:
        result = []
        for col in df.select_dtypes(include="object").columns:
            col_lower = col.lower()
            series = df[col].dropna()

            if any(k in col_lower for k in ("email", "mail")):
                invalid = series[~series.str.contains(r"^[\w.\-+]+@[\w.\-]+\.\w+$", na=False)]
                if len(invalid) > 0:
                    result.append(DetectedAnomaly(
                        column_name=col,
                        anomaly_type="invalid_email_format",
                        description=f"Найдено {len(invalid)} невалидных email в колонке «{col}»",
                        affected_rows=len(invalid),
                        sample_values={"invalid_samples": invalid.head(3).tolist()},
                        severity_hint="medium",
                    ))

            elif any(k in col_lower for k in ("phone", "tel", "телефон")):
                invalid = series[~series.str.replace(r"[\s\-\(\)\+]", "", regex=True).str.match(r"^\d{7,15}$")]
                if len(invalid) > 0:
                    result.append(DetectedAnomaly(
                        column_name=col,
                        anomaly_type="invalid_phone_format",
                        description=f"Найдено {len(invalid)} невалидных телефонов в колонке «{col}»",
                        affected_rows=len(invalid),
                        sample_values={"invalid_samples": invalid.head(3).tolist()},
                        severity_hint="low",
                    ))

            elif any(k in col_lower for k in ("date", "дата", "created", "updated")):
                parsed = pd.to_datetime(series, errors="coerce")
                invalid_count = parsed.isna().sum()
                if invalid_count > 0:
                    result.append(DetectedAnomaly(
                        column_name=col,
                        anomaly_type="invalid_date_format",
                        description=f"Найдено {invalid_count} значений, которые не парсятся как дата, в колонке «{col}»",
                        affected_rows=int(invalid_count),
                        sample_values={"invalid_samples": series[parsed.isna()].head(3).tolist()},
                        severity_hint="medium",
                    ))
        return result

    def _compute_stats(self, df: pd.DataFrame) -> dict:
        stats: dict = {
            "shape": {"rows": len(df), "columns": len(df.columns)},
            "dtypes": df.dtypes.astype(str).to_dict(),
            "columns": {},
        }
        for col in df.columns:
            col_stat: dict = {
                "dtype": str(df[col].dtype),
                "null_count": int(df[col].isna().sum()),
                "unique_count": int(df[col].nunique()),
            }
            if df[col].dtype in (np.float64, np.int64, np.float32, np.int32):
                desc = df[col].describe()
                col_stat["numeric"] = {
                    k: round(float(v), 4) for k, v in desc.items()
                }
            stats["columns"][col] = col_stat
        return stats

    def _compute_quality_score(self, df: pd.DataFrame, anomalies: list[DetectedAnomaly]) -> float:
        if len(df) == 0:
            return 0.0
        severity_weights = {"low": 1, "medium": 3, "high": 8, "critical": 20}
        total_penalty = sum(severity_weights.get(a.severity_hint, 3) for a in anomalies)
        score = max(0.0, 100.0 - total_penalty)
        return round(score, 2)
