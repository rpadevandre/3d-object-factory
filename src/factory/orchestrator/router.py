"""Router del Orchestrator: convierte eventos en tareas para el siguiente agente.

Esta tabla ES el flujo de la fabrica.
"""
from factory.memory.redis_bus import EventBus
from factory.models import Event, Task

# evento -> [(agente_destino, tipo_de_tarea, mapeo_de_input)]
ROUTES: dict[str, list[tuple[str, str]]] = {
    "opportunities.detected": [("audience_research", "profile_audience")],
    "personas.ready":         [("product_planner", "plan_products")],
    "specs.approved":         [("generation_3d", "generate_asset")],
    "asset.generated":        [("quality_control", "validate_asset")],
    "qc.approved":            [("asset_librarian", "catalog_asset")],
    "qc.rejected":            [("generation_3d", "regenerate_with_feedback")],
    "asset.cataloged":        [("publisher", "publish_asset")],
    "listing.live":           [("sales_tracker", "register_listing")],
    "sales.synced":           [("learning", "maybe_learn")],
    "strategy.updated":       [("market_research", "reload_strategy")],
    # qc.failed_final y listing.pending_approval no rutean: terminan en dashboard
}


async def route_event(bus: EventBus, event: Event) -> list[Task]:
    tasks = []
    for agent_key, task_type in ROUTES.get(event.type, []):
        task = Task(type=task_type, input=event.data, parent_event=event.id)
        await bus.push_task(agent_key, task)
        tasks.append(task)
    return tasks
