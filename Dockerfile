FROM python:3.12-slim

WORKDIR /app

# Dependencias de sistema minimas (trimesh no requiere GUI)
RUN apt-get update && apt-get install -y --no-install-recommends gcc g++ && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
COPY src ./src
COPY scripts ./scripts
COPY config ./config

RUN pip install --no-cache-dir -e .

ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "factory.orchestrator.orchestrator"]
