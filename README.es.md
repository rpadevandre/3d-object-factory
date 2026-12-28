# 3D Object Factory 🏭

Fábrica autónoma de activos 3D basada en **Agent Swarms**: descubre oportunidades de mercado, genera modelos 3D comercializables, los valida, publica, mide ventas y optimiza continuamente sus ingresos.

```
Investigar → Segmentar → Planificar → Generar → Validar → Almacenar → Publicar → Medir → Aprender → ↺
```

## Arquitectura

- **9 agentes especializados** (`src/factory/agents/`) que se comunican por **Redis Streams** (bus de eventos + colas con consumer groups).
- **Orchestrator** (`src/factory/orchestrator/`): rutea eventos → tareas, dispara ciclos (APScheduler) y aplica el gate de presupuesto diario.
- **Memoria compartida**: MongoDB (estado/catálogo/finanzas), Redis (trabajo), Qdrant (conocimiento vectorial).
- **Pipeline 3D**: generadores intercambiables (mock procedural / Meshy API), post-proceso Blender headless (`pipeline3d/blender/`), QC con `trimesh` + auto-reparación.
- **Publicación**: adapters por marketplace (Sketchfab API real; modo `dry_run` simulado para todo canal).
- **Dashboard API** (FastAPI): finanzas, ROI por nicho, pipeline, estado del bandit y cola de aprobación humana.
- **Aprendizaje**: Thompson Sampling por nicho + estrategia versionada que retroalimenta la investigación.

| Agente | Stream | Rol |
|---|---|---|
| MarketResearchAgent | `tasks:market_research` | Oportunidades con score y ROI esperado |
| AudienceResearchAgent | `tasks:audience_research` | Buyer personas por oportunidad |
| ProductPlannerAgent | `tasks:product_planner` | Documento de diseño (PDD) |
| Generation3DAgent | `tasks:generation_3d` | Generación + export GLB/FBX/OBJ/STL |
| QualityControlAgent | `tasks:quality_control` | Validación + auto-fix de mallas |
| AssetLibrarianAgent | `tasks:asset_librarian` | Catálogo, versionado, checksums |
| PublisherAgent | `tasks:publisher` | Copy SEO + publicación multicanal |
| SalesTrackerAgent | `tasks:sales_tracker` | Ventas, costos, ROI |
| LearningAgent | `tasks:learning` | Bandit de nichos + strategy updates |

## Quickstart

### Demo sin infraestructura (recomendado para empezar)

Corre el ciclo completo en memoria (mongomock + fakeredis), generando mallas reales con trimesh:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python scripts/demo_cycle.py
```

### Con infraestructura (Docker)

```bash
cp .env.example .env          # completar claves si las tienes
make up                       # mongo + redis + qdrant
make seed                     # indices + primer ciclo encolado
make agents                   # terminal 1: los 9 agentes
make orchestrator             # terminal 2: orquestador + scheduler
make api                      # terminal 3: dashboard http://localhost:8000/docs
```

O todo dockerizado: `docker compose up --build`.

### Tests

```bash
pytest -q     # unitarios + integración end-to-end del enjambre
```

## Modos de operación

| Variable | Valores | Efecto |
|---|---|---|
| `GENERATION_PROVIDER` | `mock` / `meshy` | Geometría procedural local o API real |
| `PUBLISH_MODE` | `dry_run` / `live` | Publicación simulada o real (Sketchfab) |
| `HUMAN_GATE_PUBLISH` | `true` / `false` | Aprobación humana antes de publicar |
| `ANTHROPIC_API_KEY` | vacío / clave | Sin clave: los agentes usan mocks deterministas |
| `DAILY_BUDGET_USD` | float | Límite duro de gasto diario |

El sistema **funciona completo sin ninguna clave externa** (modo demo) y se "enciende" gradualmente añadiendo claves.

## Endpoints clave del dashboard

- `GET /metrics/finance` — ingresos, costos, ROI global
- `GET /metrics/finance/by-niche` — ROI por nicho
- `GET /metrics/pipeline` — embudo de activos y tasas de QC
- `GET /niches/bandit` — estado del Thompson Sampling
- `GET /approvals/pending` + `POST /approvals/{id}/approve` — human gate
- `POST /cycles/research/trigger` — disparar investigación manualmente

## Estructura

```
src/factory/
├── orchestrator/   # router de eventos, scheduler, presupuesto
├── agents/         # los 9 agentes (BaseAgent + especializados)
├── pipeline3d/     # generadores, validadores trimesh, script bpy
├── publishing/     # adapters por marketplace
├── memory/         # Mongo, Redis Streams, Qdrant
├── llm/            # cliente Anthropic con modo mock
├── models/         # contratos Pydantic (esquema lógico de Mongo)
└── api/            # dashboard FastAPI
```

## Puntos de extensión hacia producción

1. **Scrapers reales** en `MarketResearchAgent._collect_market_data` (respetando ToS/robots.txt de cada marketplace; TurboSquid no tiene API pública de publicación).
2. **Generación real**: `GENERATION_PROVIDER=meshy` o un generador self-hosted (Hunyuan3D/TRELLIS) implementando `BaseGenerator`.
3. **Post-proceso Blender**: invocar `pipeline3d/blender/export_pipeline.py` para FBX/decimación/UVs profesionales.
4. **Embeddings**: conectar `memory/vector_store.py` con el modelo de embeddings elegido y alimentar `kb_winning_prompts` / `kb_failure_patterns`.
5. **Ventas reales**: implementar `fetch_sales` por canal (API de seller o parser de emails con Gmail API).
6. **Despliegue GCP**: workers en Cloud Run/GKE, Redis→Memorystore, Mongo→Atlas, réplica de `data/factory` a GCS.

## Avisos

- Revisa los Términos de Servicio de cada marketplace sobre contenido generado por IA y automatización de publicación.
- Evita generar IP protegida (personajes/marcas). Añade un check de IP en QC antes de operar en vivo.
- El límite de presupuesto (`DAILY_BUDGET_USD`) es el seguro de la autonomía: no lo desactives.
