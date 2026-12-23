import pytest
from fastapi.testclient import TestClient

from store_builder.app import create_app
from store_builder.core.config import Settings
from store_builder.core.database import require_replica_set


def test_health_with_real_database() -> None:
    with TestClient(create_app(Settings(app_env="test"))) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_standalone_database_is_refused() -> None:
    class Admin:
        async def command(self, _: str) -> dict:
            return {"isWritablePrimary": True}

    class Standalone:
        admin = Admin()

    with pytest.raises(RuntimeError, match="replica set"):
        await require_replica_set(Standalone())  # type: ignore[arg-type]
