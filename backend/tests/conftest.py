from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    with (
        patch("app.main.init_db"),
        patch("app.db.session.check_database", return_value=(True, "connected")),
    ):
        with TestClient(app) as test_client:
            yield test_client
