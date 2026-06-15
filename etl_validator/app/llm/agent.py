import json
import asyncio
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.output_parsers import PydanticOutputParser
from langchain_core.exceptions import OutputParserException
from pydantic import BaseModel, Field
from app.core.config import get_settings
from app.core.logger import get_logger
from app.etl.quality_checker import DetectedAnomaly
from app.llm.schemas import LLMAnalysisResult

logger = get_logger(__name__)
settings = get_settings()

VALID_CATEGORIES = [
    "schema_error",
    "outlier",
    "missing_data",
    "business_rule_violation",
    "format_error",
    "duplicate",
    "unknown",
]


class AnomalyAnalysisOutput(BaseModel):
    category: str = Field(description=f"Категория из: {VALID_CATEGORIES}")
    explanation: str = Field(description="Объяснение аномалии на русском, 1-2 предложения")
    suggestions: list[dict] = Field(
        description="Список трансформаций, каждая: {title, description, pandas_code, priority}"
    )


CLASSIFICATION_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """Ты — эксперт по качеству данных. Анализируй аномалии в датасете и возвращай структурированный ответ.

Доступные категории: schema_error, outlier, missing_data, business_rule_violation, format_error, duplicate, unknown.

Для каждой трансформации пиши рабочий Pandas-код. Переменная датафрейма всегда называется `df`.

{format_instructions}"""),
    ("human", """Аномалия обнаружена:
- Колонка: {column_name}
- Тип аномалии: {anomaly_type}
- Описание: {description}
- Примеры значений: {sample_values}
- Затронуто строк: {affected_rows}

Классифицируй аномалию и предложи 1-2 трансформации для её исправления."""),
])


class LLMAgent:
    def __init__(self):
        self.llm = ChatOpenAI(
            model=settings.openai_model,
            openai_api_key=settings.openai_api_key,
            temperature=0.1,
            max_retries=settings.llm_max_retries,
        )
        self.parser = PydanticOutputParser(pydantic_object=AnomalyAnalysisOutput)
        self.chain = CLASSIFICATION_PROMPT | self.llm | self.parser

    async def analyze_anomalies(
        self, anomalies: list[DetectedAnomaly]
    ) -> list[LLMAnalysisResult]:
        if not anomalies:
            return []

        if not settings.openai_api_key:
            logger.warning("OPENAI_API_KEY не задан — LLM-классификация пропущена")
            return self._fallback_results(anomalies)

        tasks = [self._analyze_single(a) for a in anomalies]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        output = []
        for anomaly, result in zip(anomalies, results):
            if isinstance(result, Exception):
                logger.warning(
                    "ошибка LLM-классификации",
                    anomaly_type=anomaly.anomaly_type,
                    error=str(result),
                )
                output.append(self._fallback_single(anomaly))
            else:
                output.append(result)
        return output

    async def _analyze_single(self, anomaly: DetectedAnomaly) -> LLMAnalysisResult:
        try:
            result: AnomalyAnalysisOutput = await self.chain.ainvoke({
                "column_name": anomaly.column_name,
                "anomaly_type": anomaly.anomaly_type,
                "description": anomaly.description,
                "sample_values": json.dumps(anomaly.sample_values, ensure_ascii=False),
                "affected_rows": anomaly.affected_rows,
                "format_instructions": self.parser.get_format_instructions(),
            })
            category = result.category if result.category in VALID_CATEGORIES else "unknown"
            return LLMAnalysisResult(
                column_name=anomaly.column_name,
                anomaly_type=anomaly.anomaly_type,
                category=category,
                explanation=result.explanation,
                suggestions=result.suggestions,
            )
        except OutputParserException as e:
            logger.warning("ошибка парсинга ответа LLM", error=str(e))
            return self._fallback_single(anomaly)

    def _fallback_single(self, anomaly: DetectedAnomaly) -> LLMAnalysisResult:
        category_map = {
            "missing_values": "missing_data",
            "duplicate_rows": "duplicate",
            "statistical_outlier": "outlier",
            "mixed_types": "schema_error",
            "invalid_email_format": "format_error",
            "invalid_phone_format": "format_error",
            "invalid_date_format": "format_error",
        }
        category = category_map.get(anomaly.anomaly_type, "unknown")
        return LLMAnalysisResult(
            column_name=anomaly.column_name,
            anomaly_type=anomaly.anomaly_type,
            category=category,
            explanation=f"Автоматическая классификация: {anomaly.description}",
            suggestions=[self._default_suggestion(anomaly)],
        )

    def _fallback_results(self, anomalies: list[DetectedAnomaly]) -> list[LLMAnalysisResult]:
        return [self._fallback_single(a) for a in anomalies]

    def _default_suggestion(self, anomaly: DetectedAnomaly) -> dict:
        col = anomaly.column_name
        suggestions_map = {
            "missing_values": {
                "title": f"Заполнить пропуски в «{col}»",
                "description": "Заменить NaN медианой для числовых или 'unknown' для строк",
                "pandas_code": (
                    f"if df['{col}'].dtype in ['float64', 'int64']:\n"
                    f"    df['{col}'] = df['{col}'].fillna(df['{col}'].median())\n"
                    f"else:\n"
                    f"    df['{col}'] = df['{col}'].fillna('unknown')"
                ),
                "priority": 7,
            },
            "duplicate_rows": {
                "title": "Удалить дублирующиеся строки",
                "description": "Оставить первое вхождение каждой дублирующейся строки",
                "pandas_code": "df = df.drop_duplicates(keep='first').reset_index(drop=True)",
                "priority": 9,
            },
            "statistical_outlier": {
                "title": f"Обработать выбросы в «{col}»",
                "description": "Обрезать значения по 1-му и 99-му перцентилю",
                "pandas_code": (
                    f"q_low = df['{col}'].quantile(0.01)\n"
                    f"q_high = df['{col}'].quantile(0.99)\n"
                    f"df['{col}'] = df['{col}'].clip(q_low, q_high)"
                ),
                "priority": 5,
            },
        }
        default = {
            "title": f"Исправить «{col}»",
            "description": anomaly.description,
            "pandas_code": f"# Требует ручного анализа колонки '{col}'",
            "priority": 3,
        }
        return suggestions_map.get(anomaly.anomaly_type, default)
