import pytest
import pandas as pd
import numpy as np
from app.etl.quality_checker import QualityChecker
from app.etl.transformer import DataTransformer
from app.etl.extractor import DataExtractor


@pytest.fixture
def sample_df():
    return pd.DataFrame({
        "id": [1, 2, 3, 4, 5, 2],
        "email": ["a@b.com", "bad-email", "c@d.com", None, "e@f.com", "a@b.com"],
        "price": [10.0, 20.0, 9999.0, 15.0, None, 20.0],
        "name": ["  Alice ", "Bob", "Carol", "Dave", "Eve", "Bob"],
    })


class TestQualityChecker:
    def setup_method(self):
        self.checker = QualityChecker()

    def test_detects_missing_values(self, sample_df):
        anomalies, _, _ = self.checker.check(sample_df)
        types = [a.anomaly_type for a in anomalies]
        assert "missing_values" in types

    def test_detects_duplicates(self, sample_df):
        anomalies, _, _ = self.checker.check(sample_df)
        types = [a.anomaly_type for a in anomalies]
        assert "duplicate_rows" in types

    def test_detects_outliers(self):
        df = pd.DataFrame({"value": list(range(100)) + [10000]})
        anomalies, _, _ = self.checker.check(df)
        types = [a.anomaly_type for a in anomalies]
        assert "statistical_outlier" in types

    def test_detects_invalid_email(self, sample_df):
        anomalies, _, _ = self.checker.check(sample_df)
        types = [a.anomaly_type for a in anomalies]
        assert "invalid_email_format" in types

    def test_quality_score_range(self, sample_df):
        _, _, score = self.checker.check(sample_df)
        assert 0.0 <= score <= 100.0

    def test_clean_data_has_high_score(self):
        df = pd.DataFrame({"a": range(50), "b": [f"x{i}" for i in range(50)]})
        _, _, score = self.checker.check(df)
        assert score > 85

    def test_column_stats_shape(self, sample_df):
        _, stats, _ = self.checker.check(sample_df)
        assert "shape" in stats
        assert stats["shape"]["rows"] == len(sample_df)


class TestDataTransformer:
    def setup_method(self):
        self.transformer = DataTransformer()

    def test_normalizes_column_names(self):
        df = pd.DataFrame({"First Name": [1], "  LAST-NAME  ": [2]})
        result = self.transformer.transform(df)
        assert "first_name" in result.columns
        assert "last_name" in result.columns

    def test_strips_whitespace(self, sample_df):
        result = self.transformer.transform(sample_df)
        assert result["name"].iloc[0] == "Alice"

    def test_infers_numeric_types(self):
        df = pd.DataFrame({"amount": ["10", "20", "30", "40"]})
        result = self.transformer.transform(df)
        assert pd.api.types.is_numeric_dtype(result["amount"])

    def test_does_not_lose_rows(self, sample_df):
        result = self.transformer.transform(sample_df)
        assert len(result) == len(sample_df)


class TestDataExtractor:
    def setup_method(self):
        self.extractor = DataExtractor()

    def test_raises_on_missing_file(self):
        with pytest.raises(FileNotFoundError):
            self.extractor.extract("/tmp/nonexistent_file_12345.csv")

    def test_raises_on_unsupported_format(self, tmp_path):
        f = tmp_path / "data.txt"
        f.write_text("hello")
        with pytest.raises(ValueError, match="Формат не поддерживается"):
            self.extractor.extract(str(f))

    def test_reads_csv(self, tmp_path):
        f = tmp_path / "test.csv"
        f.write_text("a,b\n1,2\n3,4")
        df = self.extractor.extract(str(f))
        assert len(df) == 2
        assert list(df.columns) == ["a", "b"]
