import pytest
from app import create_app
from app.config import ClientTestConfig


@pytest.fixture()
def client_app():
    return create_app(ClientTestConfig)


@pytest.fixture()
def client(client_app):
    return client_app.test_client()
