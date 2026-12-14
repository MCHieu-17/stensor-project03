import httpx
import pytest
from stensor_agent_kit import AgentSettings
from stensor_agent_kit.testing import ListSink, make_echo_agent

AUTH = {"Authorization": "Bearer test-token"}


@pytest.fixture
def sink():
    return ListSink()


@pytest.fixture
async def client(sink, tmp_path):
    settings = AgentSettings(internal_token="test-token", storage_root=tmp_path)
    app = make_echo_agent().build_app(settings=settings, sink=sink)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://agent", headers=AUTH
        ) as c:
            yield c
