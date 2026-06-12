"""Contrato comun de todos los agentes del enjambre.

Ciclo de vida de un agente:
  1. Consume tareas de su stream (tasks:<key>) via consumer group.
  2. Registra el run en agent_runs (observabilidad).
  3. Ejecuta handle(task) -> lista de Eventos.
  4. Emite eventos al bus; el Orchestrator los rutea como nuevas tareas.
  5. ACK solo si todo fue bien; si no, el mensaje queda pendiente para reintento.
"""
import traceback
from abc import ABC, abstractmethod
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase
from rich.console import Console

from factory.memory.redis_bus import EventBus, agent_stream
from factory.models import Event, Task

console = Console()


class BaseAgent(ABC):
    name: str = "base"          # nombre legible
    key: str = "base"           # clave de stream: tasks:<key>

    def __init__(self, bus: EventBus, db: AsyncIOMotorDatabase):
        self.bus = bus
        self.db = db

    # ---------------- runtime ----------------

    async def run_forever(self) -> None:
        stream = agent_stream(self.key)
        console.log(f"[bold cyan]{self.name}[/] escuchando {stream}")
        async for msg_id, payload in self.bus.consume(stream, consumer=self.name):
            task = Task(**payload)
            ok = await self.execute(task)
            if ok:
                await self.bus.ack(stream, msg_id)

    async def execute(self, task: Task) -> bool:
        """Ejecuta una tarea con observabilidad. Devuelve True si debe hacerse ACK."""
        run = {
            "_id": f"run-{task.id}-{self.key}",
            "agent": self.name, "task_type": task.type, "task_id": task.id,
            "status": "running", "started_at": datetime.now(timezone.utc),
        }
        await self.db.agent_runs.replace_one({"_id": run["_id"]}, run, upsert=True)
        try:
            events = await self.handle(task) or []
            for ev in events:
                ev.emitted_by = self.name
                await self.bus.emit_event(ev)
            await self._finish_run(run["_id"], "ok")
            console.log(f"[green]{self.name}[/] {task.type} ok -> {[e.type for e in events]}")
            return True
        except Exception as exc:  # noqa: BLE001
            err = f"{exc}\n{traceback.format_exc()}"
            await self._finish_run(run["_id"], "error", err)
            console.log(f"[red]{self.name}[/] {task.type} ERROR: {exc}")
            return False  # sin ACK -> reintento / dead-letter

    async def _finish_run(self, run_id: str, status: str, error: str | None = None) -> None:
        await self.db.agent_runs.update_one(
            {"_id": run_id},
            {"$set": {"status": status, "error": error,
                      "finished_at": datetime.now(timezone.utc)}},
        )

    # ---------------- helpers ----------------

    async def record_cost(self, kind: str, amount_usd: float,
                          ref_id: str = "", detail: str = "") -> None:
        from factory.models import Cost
        cost = Cost(scope="asset" if ref_id else "system", ref_id=ref_id,
                    kind=kind, amount_usd=amount_usd, detail=detail)
        await self.db.costs.insert_one(cost.model_dump(by_alias=True))

    @abstractmethod
    async def handle(self, task: Task) -> list[Event]:
        """Logica del agente. Devuelve eventos a emitir."""
