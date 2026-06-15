# ETL Pipeline с LLM-валидацией данных

Агент мониторинга качества данных — обнаруживает аномалии, классифицирует ошибки и предлагает трансформации с помощью языковой модели.

## Стек

- **FastAPI** — REST API и дашборд
- **LangChain** — LLM-агент для анализа аномалий
- **Pandas** — обработка и валидация данных
- **PostgreSQL** — хранение результатов и истории пайплайна
- **Docker / Docker Compose** — окружение

## Архитектура

```
data source (CSV / API)
        │
        ▼
  ETL Extractor
        │
        ▼
  Pandas Transformer ──► Quality Checker
        │                       │
        ▼                       ▼
  PostgreSQL Loader      LLM Agent (LangChain)
                                │
                        классификация ошибок
                        предложение фиксов
                                │
                                ▼
                        FastAPI Dashboard
```

## Быстрый старт

```bash
cp .env.example .env
# вставить OPENAI_API_KEY в .env

docker compose up --build
```

Дашборд: http://localhost:8000  
Swagger: http://localhost:8000/docs

## Локально без Docker

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# запустить PostgreSQL отдельно, прописать DATABASE_URL в .env

alembic upgrade head
uvicorn app.main:app --reload
```

## Запуск пайплайна вручную

```bash
# через API
curl -X POST http://localhost:8000/api/v1/pipeline/run \
  -H "Content-Type: application/json" \
  -d '{"source": "data/samples/sales.csv", "dataset_name": "sales_q1"}'

# или скриптом
python scripts/run_pipeline.py --source data/samples/sales.csv
```

## Структура проекта

```
app/
  api/          — роуты FastAPI
  core/         — конфиг, логгер, БД
  etl/          — extract / transform / load
  llm/          — LangChain агент и цепочки
  models/       — SQLAlchemy модели
  schemas/      — Pydantic схемы
dashboard/      — HTML шаблоны дашборда
migrations/     — Alembic миграции
tests/          — pytest
data/samples/   — тестовые датасеты
scripts/        — CLI утилиты
```

## Что делает агент

1. **Обнаружение аномалий** — статистические выбросы, пропуски, дубликаты, типовые несоответствия
2. **LLM-классификация** — агент получает описание аномалии и присваивает категорию: `schema_error`, `outlier`, `missing_data`, `business_rule_violation`, `format_error`
3. **Предложение трансформаций** — LLM генерирует конкретный Pandas-код для исправления
4. **Хранение истории** — каждый прогон пайплайна сохраняется в PostgreSQL с метриками качества
5. **Дашборд** — наглядная сводка по прогонам, ошибкам, динамика качества
