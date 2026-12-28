# 3D Object Factory

**What happens when an automatically generated asset fails quality control?** Nine Python agents pass work through an event router. The mesh validator checks the geometry before a listing can advance. A failed check can return the asset for repair, with a limit on attempts.

[Event routing](src/factory/orchestrator/router.py) · [Mesh checks](src/factory/pipeline3d/validators/mesh_checks.py) · [Cycle tests](tests/test_swarm_cycle.py) · [Guía en español](README.es.md)

```mermaid
flowchart LR
    A[Market signal] --> B[Audience and spec] --> C[Generate mesh]
    C --> D{Quality checks}
    D -->|Pass| E[Catalog] --> F[Dry-run listing]
    D -->|Retry| C
    D -->|Limit reached| G[Reject]
    F --> H[Synthetic feedback]
```

## Run the local demonstration

Use a clean virtual environment with Python 3.12. Run from the repository root.

```sh
python -m pip install -r requirements-ci.txt
python -m pip install --no-deps -e .
python scripts/demo_cycle.py
python -m pytest -q
```

The demo creates real meshes with Trimesh. It uses in-memory substitutes for MongoDB and Redis, mock generation and dry-run listing adapters. The sample revenue is synthetic. A listing marked live in this sandbox has never reached a marketplace.

## A failure worth reproducing

The original development install lacked the simplification backend. The repair routine caught the error and returned no mesh. The regression test starts with a 5,120-triangle sphere, rejects it against a 500-triangle budget, then checks the repaired geometry. Run `python -m pytest tests/test_mesh_checks.py -v` to inspect that boundary.

Running a demo also used to rewrite the checked-in strategy. The demo now copies configuration into a temporary workspace and a [regression test](tests/test_demo_isolation.py) verifies the original file stays unchanged.

## Limits

The sandbox drains queues sequentially. It does not establish multi-worker delivery guarantees, artistic quality, real-world demand or marketplace acceptance. See the [Spanish documentation](README.es.md) for the service layout and optional integrations.

## When a repair only partly works

The agent used to approve a repaired mesh if it met the triangle and closure requirements, even if a degenerate face remained. The same checks now run before and after repair. The [regression test](tests/test_repair_policy.py) simulates two repair outcomes and checks the saved report and routing decision. The [mesh tests](tests/test_mesh_checks.py) exercise the real geometry library separately.
