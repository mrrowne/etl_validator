import pandas as pd
from pathlib import Path
from app.core.logger import get_logger

logger = get_logger(__name__)


class DataExtractor:
    SUPPORTED_FORMATS = {".csv", ".json", ".parquet", ".xlsx"}

    def extract(self, source: str) -> pd.DataFrame:
        path = Path(source)

        if not path.exists():
            raise FileNotFoundError(f"Источник не найден: {source}")

        suffix = path.suffix.lower()
        if suffix not in self.SUPPORTED_FORMATS:
            raise ValueError(f"Формат не поддерживается: {suffix}")

        logger.info("извлечение данных", source=source, format=suffix)

        readers = {
            ".csv": self._read_csv,
            ".json": self._read_json,
            ".parquet": self._read_parquet,
            ".xlsx": self._read_excel,
        }
        df = readers[suffix](path)
        logger.info("данные извлечены", rows=len(df), columns=list(df.columns))
        return df

    def _read_csv(self, path: Path) -> pd.DataFrame:
        for enc in ("utf-8", "cp1251", "latin-1"):
            try:
                return pd.read_csv(path, encoding=enc)
            except UnicodeDecodeError:
                continue
        raise ValueError("Не удалось определить кодировку файла")

    def _read_json(self, path: Path) -> pd.DataFrame:
        return pd.read_json(path)

    def _read_parquet(self, path: Path) -> pd.DataFrame:
        return pd.read_parquet(path)

    def _read_excel(self, path: Path) -> pd.DataFrame:
        return pd.read_excel(path)
