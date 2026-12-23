from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from store_builder.core.errors import AppError, install_error_handlers


class Form(BaseModel):
    password: str = Field(min_length=12)


def client() -> TestClient:
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/expected")
    async def expected() -> None:
        raise AppError(
            409, "busy", "A job is running.", "Wait for it.", work_saved=True, job_id="j"
        )

    @app.get("/crash")
    async def crash() -> None:
        raise RuntimeError("internal detail")

    @app.post("/form")
    async def form(_: Form) -> None: ...

    return TestClient(app, raise_server_exceptions=False)


def test_expected_error() -> None:
    response = client().get("/expected")
    assert response.status_code == 409
    assert response.json()["error"] == {
        "code": "busy",
        "message": "A job is running.",
        "work_saved": True,
        "next_action": "Wait for it.",
        "job_id": "j",
    }


def test_crash_hides_details() -> None:
    response = client().get("/crash")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "unexpected"
    assert "internal detail" not in response.text


def test_invalid_input_names_the_field_but_not_the_value() -> None:
    response = client().post("/form", json={"password": "hunter2"})
    assert response.status_code == 422
    assert "password" in response.json()["error"]["fields"]
    assert "hunter2" not in response.text


def test_unknown_address_and_wrong_method_use_the_same_format() -> None:
    assert client().get("/nothing").json()["error"]["code"] == "not_found"
    assert client().get("/form").json()["error"]["code"] == "request_refused"
