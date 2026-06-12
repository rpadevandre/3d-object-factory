import os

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
