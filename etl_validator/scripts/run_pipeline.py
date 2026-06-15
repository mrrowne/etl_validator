#!/usr/bin/env python
"""
Запуск ETL-пайплайна из командной строки.
Использование:
    python scripts/run_pipeline.py --source data/samples/sales.csv --name sales_q1
"""
import asyncio
import typer
from rich.console import Console
from rich.table import Table
from rich import print as rprint

app = typer.Typer()
console = Console()


@app.command()
def main(
    source: str = typer.Option(..., "--source", "-s", help="Путь к файлу данных"),
    name: str = typer.Option("dataset", "--name", "-n", help="Название датасета"),
):
    asyncio.run(_run(source, name))


async def _run(source: str, dataset_name: str):
    import sys
    import os
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

    from app.core.config import get_settings
    from app.core.logger import setup_logging
    from app.core.database import AsyncSessionLocal
    from app.etl.pipeline import PipelineOrchestrator

    setup_logging()
    settings = get_settings()

    console.rule("[bold purple]ETL Validator[/bold purple]")
    console.print(f"[cyan]Источник:[/cyan] {source}")
    console.print(f"[cyan]Датасет:[/cyan] {dataset_name}")
    console.print()

    async with AsyncSessionLocal() as session:
        orchestrator = PipelineOrchestrator()
        with console.status("[bold green]Запуск пайплайна..."):
            run = await orchestrator.run(session, source=source, dataset_name=dataset_name)
            await session.commit()

    score = run.quality_score or 0
    color = "green" if score >= 70 else "yellow" if score >= 50 else "red"

    console.print(f"\n[bold]Прогон #{run.id}[/bold] завершён со статусом [{color}]{run.status.value}[/{color}]")
    console.print(f"Балл качества: [{color}]{score:.1f}/100[/{color}]")
    console.print(f"Строк: {run.total_rows}, Аномалий: {run.anomaly_count}")

    if run.anomalies:
        table = Table(title="Найденные аномалии", show_lines=True)
        table.add_column("Колонка", style="cyan")
        table.add_column("Тип")
        table.add_column("Категория", style="magenta")
        table.add_column("Серьёзность")
        table.add_column("Строк")

        for a in run.anomalies:
            sev_color = {"critical": "red", "high": "yellow", "medium": "blue", "low": "green"}.get(a.severity.value, "white")
            table.add_row(
                a.column_name,
                a.anomaly_type,
                a.category.value,
                f"[{sev_color}]{a.severity.value}[/{sev_color}]",
                str(a.affected_rows or "—"),
            )
        console.print(table)

    if run.error_message:
        console.print(f"\n[red]Ошибка:[/red] {run.error_message}")


if __name__ == "__main__":
    app()
