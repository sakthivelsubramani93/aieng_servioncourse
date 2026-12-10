import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy.pool import StaticPool

from main import app, get_session


@pytest.fixture(name="session")
def session_fixture():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )
    SQLModel.metadata.create_all(test_engine)
    with Session(test_engine) as session:
        yield session
    SQLModel.metadata.drop_all(test_engine)


@pytest.fixture(name="client")
def client_fixture(session):
    def get_test_session():
        yield session

    app.dependency_overrides[get_session] = get_test_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register_and_login(client):
    response = client.post(
        "/auth/register",
        json={"username": "pytest_user", "password": "TestPassword123!"}
    )
    assert response.status_code == 201

    response = client.post(
        "/auth/login",
        json={"username": "pytest_user", "password": "TestPassword123!"}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["message"] == "TaskFlow API is running"


def test_register_and_login(client):
    headers = register_and_login(client)
    assert headers["Authorization"].startswith("Bearer ")


def test_duplicate_registration(client):
    register_and_login(client)
    response = client.post(
        "/auth/register",
        json={"username": "pytest_user", "password": "AnotherPassword123!"}
    )
    assert response.status_code == 409


def test_invalid_login(client):
    client.post(
        "/auth/register",
        json={"username": "login_user", "password": "CorrectPassword123!"}
    )
    response = client.post(
        "/auth/login",
        json={"username": "login_user", "password": "wrong"}
    )
    assert response.status_code == 401


def test_task_crud(client):
    headers = register_and_login(client)

    created = client.post(
        "/tasks/",
        headers=headers,
        json={"title": "Write tests", "description": "Pytest CRUD test"}
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    fetched = client.get(f"/tasks/{task_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "Write tests"

    updated = client.patch(
        f"/tasks/{task_id}",
        headers=headers,
        json={"completed": True}
    )
    assert updated.status_code == 200
    assert updated.json()["completed"] is True

    listed = client.get("/tasks/?completed=true", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    deleted = client.delete(f"/tasks/{task_id}", headers=headers)
    assert deleted.status_code == 204

    missing = client.get(f"/tasks/{task_id}", headers=headers)
    assert missing.status_code == 404


def test_protected_route_requires_token(client):
    response = client.get("/tasks/")
    assert response.status_code == 401


def test_background_task(client):
    headers = register_and_login(client)
    response = client.post("/tasks/background", headers=headers)
    assert response.status_code == 200
    assert response.json()["message"] == "Background task scheduled"


def test_invalid_task_payload(client):
    headers = register_and_login(client)
    response = client.post(
        "/tasks/",
        headers=headers,
        json={"title": 123}
    )
    assert response.status_code == 422
