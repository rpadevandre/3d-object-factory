from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class GenerationResult:
    files: dict[str, str] = field(default_factory=dict)  # formato -> path
    cost_usd: float = 0.0
    gpu_minutes: float = 0.0


class BaseGenerator(ABC):
    name: str = "base"

    @abstractmethod
    async def generate(self, prompt: str, seed: int, formats: list[str],
                       tris_budget: int, out_dir: Path,
                       feedback: list[dict]) -> GenerationResult: ...
