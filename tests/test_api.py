import pytest
from fastapi.testclient import TestClient
from api.main import app
from utils.security import SECRET_API_KEY 


@pytest.fixture(scope="module")
def client():
    """
    Create a single, module-scoped client that runs
    the app lifespan events only once.
    """
    with TestClient(app) as c:
        yield c


class TestAPI:

    def test_get_changes_unauthorized(self, client: TestClient):
        """
        Test that a request without an API key returns 403.
        """
        response = client.get("/changes")

        # The default error for a missing header is 403, not 401
        assert response.status_code == 403

        assert response.json()["detail"] == "Not authenticated"

    def test_get_changes_authorized(self, client: TestClient):
        """
        Test that a valid API key grants access.
        """
        headers = {"x-api-key": SECRET_API_KEY}

        response = client.get("/changes", headers=headers)

        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_book_by_bad_id(self, client: TestClient):
        """
        Test that a malformed ObjectId returns a 400 Bad Request.
        """
        headers = {"x-api-key": SECRET_API_KEY}
        bad_id = "12345"

        response = client.get(f"/books/{bad_id}", headers=headers)

        assert response.status_code == 400
        assert response.json()["detail"] == "Invalid ObjectId"
