from dataclasses import dataclass, field
from typing import Any


@dataclass
class LLMAnalysisResult:
    column_name: str
    anomaly_type: str
    category: str = "unknown"
    explanation: str = ""
    suggestions: list[dict[str, Any]] = field(default_factory=list)
