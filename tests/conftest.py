import os
import shutil

os.environ["ANTHROPIC_API_KEY"] = ""

os.environ["PUBLISH_MODE"] = "dry_run"
os.environ["GENERATION_PROVIDER"] = "mock"
os.environ["HUMAN_GATE_PUBLISH"] = "false"
os.environ["ASSETS_ROOT"] = "./data/factory"

import pytest
from fakeredis import aioredis as fakeaioredis
from mongomock_motor import AsyncMongoMockClient

from factory.memory.redis_bus import EventBus


@pytest.fixture
def db():
    return AsyncMongoMockClient()["factory_test"]


@pytest.fixture
def bus():
    return EventBus(redis=fakeaioredis.FakeRedis())


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch, tmp_path):
    from factory import settings
    monkeypatch.setattr(settings, "CONFIG_DIR", shutil.copytree(settings.CONFIG_DIR, tmp_path / "config"))
    monkeypatch.setenv("ASSETS_ROOT", str(tmp_path / "assets"))
    settings.get_settings.cache_clear()
    yield
    settings.get_settings.cache_clear()
