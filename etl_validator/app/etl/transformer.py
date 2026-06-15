import pandas as pd
import numpy as np
from app.core.logger import get_logger

logger = get_logger(__name__)


class DataTransformer:
    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        logger.info("начало трансформации", rows=len(df))
        df = df.copy()
        df = self._normalize_column_names(df)
        df = self._infer_and_cast_types(df)
        df = self._strip_string_whitespace(df)
        logger.info("трансформация завершена")
        return df

    def _normalize_column_names(self, df: pd.DataFrame) -> pd.DataFrame:
        df.columns = (
            df.columns
            .str.strip()
            .str.lower()
            .str.replace(r"[\s\-]+", "_", regex=True)
            .str.replace(r"[^\w]", "", regex=True)
        )
        return df

    def _infer_and_cast_types(self, df: pd.DataFrame) -> pd.DataFrame:
        for col in df.select_dtypes(include="object").columns:
            converted = pd.to_numeric(df[col], errors="coerce")
            if converted.notna().sum() / max(df[col].notna().sum(), 1) > 0.95:
                df[col] = converted
                continue
            parsed_dates = pd.to_datetime(df[col], errors="coerce", infer_datetime_format=True)
            if parsed_dates.notna().sum() / max(df[col].notna().sum(), 1) > 0.9:
                df[col] = parsed_dates
        return df

    def _strip_string_whitespace(self, df: pd.DataFrame) -> pd.DataFrame:
        str_cols = df.select_dtypes(include="object").columns
        df[str_cols] = df[str_cols].apply(lambda s: s.str.strip() if s.dtype == object else s)
        return df
