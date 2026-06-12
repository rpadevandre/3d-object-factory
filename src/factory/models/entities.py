"""Modelos Pydantic = contrato de datos entre agentes y esquema logico de MongoDB."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


# ---------- Enums de estado ----------

class OpportunityStatus(str, Enum):
    DETECTED = "detected"
    PROFILED = "profiled"
    PLANNED = "planned"
    DISCARDED = "discarded"


class AssetStatus(str, Enum):
    GENERATING = "generating"
    QC_PENDING = "qc_pending"
    QC_FIXING = "qc_fixing"
    REJECTED = "rejected"
    CATALOGED = "cataloged"
    PUBLISHING = "publishing"
    LIVE = "live"
    RETIRED = "retired"


class QCResult(str, Enum):
    APPROVED = "APPROVED"
    AUTO_FIX = "AUTO_FIX"
    REJECTED = "REJECTED"


# ---------- Mensajeria del enjambre ----------

class Task(BaseModel):
    id: str = Field(default_factory=lambda: new_id("t"))
    type: str
    input: dict[str, Any] = {}
    parent_event: Optional[str] = None
    created_at: datetime = Field(default_factory=now_utc)


class Event(BaseModel):
    id: str = Field(default_factory=lambda: new_id("ev"))
    type: str
    data: dict[str, Any] = {}
    emitted_by: str = ""
    at: datetime = Field(default_factory=now_utc)


# ---------- Investigacion de mercado ----------

class MarketStats(BaseModel):
    avg_price: float = 0.0
    median_price: float = 0.0
    competitors: int = 0
    est_monthly_sales: float = 0.0      # inferido (densidad de reviews, ranking)
    top_seller_age_days: int = 0
    review_density: float = 0.0


class Opportunity(BaseModel):
    id: str = Field(default_factory=lambda: new_id("opp"), alias="_id")
    model_config = {"populate_by_name": True}
    created_at: datetime = Field(default_factory=now_utc)
    status: OpportunityStatus = OpportunityStatus.DETECTED
    niche: str
    category: str = ""
    keywords: list[str] = []
    market: MarketStats = MarketStats()
    score: float = 0.0
    expected_roi: float = 0.0
    confidence: float = 0.5
    sources: list[dict] = []
    strategy_version: str = "v1"


# ---------- Audiencia ----------

class Persona(BaseModel):
    id: str = Field(default_factory=lambda: new_id("per"), alias="_id")
    model_config = {"populate_by_name": True}
    opportunity_id: str
    segment: str                         # gamedev | 3dprint | archviz | vr-ar | ai-datasets | collectibles
    use_case: str = ""
    target_software: list[str] = []
    price_range: tuple[float, float] = (10.0, 50.0)
    buying_criteria: list[str] = []
    aesthetic: list[str] = []
    created_at: datetime = Field(default_factory=now_utc)


# ---------- Planificacion ----------

class SpecVariant(BaseModel):
    name: str
    tris_budget: int


class ProductSpec(BaseModel):
    id: str = Field(default_factory=lambda: new_id("spc"), alias="_id")
    model_config = {"populate_by_name": True}
    opportunity_id: str
    persona_id: str
    status: str = "approved"
    name: str
    variants: list[SpecVariant] = []
    formats: list[str] = ["glb", "fbx", "obj", "stl"]
    pbr_maps: list[str] = ["albedo", "normal", "roughness"]
    scale: str = "real-world-meters"
    rig_required: bool = False
    base_prompt: str = ""
    style_refs: list[str] = []
    complexity: str = "M"
    est_hours: float = 2.0
    pricing: dict[str, float] = {}
    projected_roi: float = 0.0
    created_at: datetime = Field(default_factory=now_utc)


# ---------- Activos ----------

class GenerationInfo(BaseModel):
    provider: str = "mock"
    prompt: str = ""
    seed: int = 0
    cost_usd: float = 0.0
    gpu_minutes: float = 0.0
    params: dict[str, Any] = {}


class Asset(BaseModel):
    id: str = Field(default_factory=lambda: new_id("ast"), alias="_id")
    model_config = {"populate_by_name": True}
    spec_id: str
    status: AssetStatus = AssetStatus.GENERATING
    slug: str = ""
    current_version: str = "v001"
    paths: dict[str, str] = {}
    generation: GenerationInfo = GenerationInfo()
    qc_attempts: int = 0
    qc_score: float = 0.0
    checksums: dict[str, str] = {}
    created_at: datetime = Field(default_factory=now_utc)


# ---------- QC ----------

class GeometryReport(BaseModel):
    tris: int = 0
    watertight: bool = False
    winding_consistent: bool = False
    degenerate_faces: int = 0
    duplicate_vertices: int = 0
    bbox_meters: list[float] = []
    tris_ok: bool = False


class QCReport(BaseModel):
    id: str = Field(default_factory=lambda: new_id("qc"), alias="_id")
    model_config = {"populate_by_name": True}
    asset_id: str
    version: str
    result: QCResult
    geometry: GeometryReport = GeometryReport()
    uv_overlap_pct: float = 0.0
    scale_ok: bool = True
    aesthetic_score: float = 0.0
    reasons: list[dict] = []
    fixes_applied: list[str] = []
    duration_s: float = 0.0
    created_at: datetime = Field(default_factory=now_utc)


# ---------- Publicacion y ventas ----------

class Listing(BaseModel):
    id: str = Field(default_factory=lambda: new_id("lst"), alias="_id")
    model_config = {"populate_by_name": True}
    asset_id: str
    channel: str
    external_id: str = ""
    url: str = ""
    title: str
    description: str = ""
    tags: list[str] = []
    category_path: str = ""
    price: float = 0.0
    currency: str = "USD"
    status: str = "draft"               # draft | pending_approval | live | retired
    published_at: Optional[datetime] = None
    views: int = 0
    created_at: datetime = Field(default_factory=now_utc)


class SaleEvent(BaseModel):
    id: str = Field(default_factory=lambda: new_id("sal"), alias="_id")
    model_config = {"populate_by_name": True}
    listing_id: str
    asset_id: str
    channel: str
    type: str = "sale"                  # sale | download | refund
    gross: float = 0.0
    fees: float = 0.0
    net: float = 0.0
    currency: str = "USD"
    occurred_at: datetime = Field(default_factory=now_utc)
    buyer_country: str = ""
    attribution: dict[str, str] = {}


class Cost(BaseModel):
    id: str = Field(default_factory=lambda: new_id("cst"), alias="_id")
    model_config = {"populate_by_name": True}
    scope: str = "asset"                # asset | system
    ref_id: str = ""
    kind: str = "gen_api"               # gen_api | gpu | llm | fees | infra
    amount_usd: float = 0.0
    occurred_at: datetime = Field(default_factory=now_utc)
    detail: str = ""


# ---------- Aprendizaje y observabilidad ----------

class NicheScore(BaseModel):
    id: str = Field(default_factory=lambda: new_id("nch"), alias="_id")
    model_config = {"populate_by_name": True}
    niche: str
    alpha: float = 1.0                  # exitos (Thompson Sampling)
    beta: float = 1.0                   # fracasos
    total_revenue: float = 0.0
    total_cost: float = 0.0
    roi: float = 0.0
    assets_count: int = 0
    updated_at: datetime = Field(default_factory=now_utc)


class AgentRun(BaseModel):
    id: str = Field(default_factory=lambda: new_id("run"), alias="_id")
    model_config = {"populate_by_name": True}
    agent: str
    task_type: str
    task_id: str = ""
    status: str = "running"
    started_at: datetime = Field(default_factory=now_utc)
    finished_at: Optional[datetime] = None
    cost_usd: float = 0.0
    error: Optional[str] = None
    output_refs: list[str] = []


class StrategyUpdate(BaseModel):
    id: str = Field(default_factory=lambda: new_id("str"), alias="_id")
    model_config = {"populate_by_name": True}
    version: str
    created_by: str = "LearningAgent"
    weights: dict[str, float] = {}
    niche_allocations: dict[str, int] = {}
    notes: str = ""
    created_at: datetime = Field(default_factory=now_utc)
