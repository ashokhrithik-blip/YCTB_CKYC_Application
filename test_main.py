import io
import pytest
from fastapi.testclient import TestClient

# Import your FastAPI app instance from main.py
from main import app

client = TestClient(app)


# ----------------------------------------------------------------------
# 1. Basic Health & Route Tests
# ----------------------------------------------------------------------

def test_root_endpoint():
    """Verify that the home dashboard endpoint responds with HTTP 200."""
    response = client.get("/")
    assert response.status_code == 200


def test_docs_available():
    """Verify that Swagger UI documentation is accessible."""
    response = client.get("/docs")
    assert response.status_code == 200


def test_batch_history_endpoint():
    """Verify that the batch history page renders correctly."""
    response = client.get("/batch-history/")
    assert response.status_code == 200


def test_404_not_found():
    """Verify that accessing a non-existent URL returns HTTP 404."""
    response = client.get("/non-existent-endpoint-xyz")
    assert response.status_code == 404


# ----------------------------------------------------------------------
# 2. Parametrized GET Endpoints Test
# ----------------------------------------------------------------------

@pytest.mark.parametrize("endpoint", [
    "/",
    "/docs",
    "/openapi.json",
    "/batch-history/",
])
def test_multiple_get_endpoints(endpoint):
    """Test all GET HTML routes in a single parametrized test."""
    response = client.get(endpoint)
    assert response.status_code == 200


# ----------------------------------------------------------------------
# 3. Upload Endpoint Tests (/upload-master/)
# ----------------------------------------------------------------------

def test_upload_master_invalid_file_extension():
    """
    Verify that uploading a non-Excel file (e.g. .txt) triggers
    the HTTP 400 validation error in main.py.
    """
    # Create a dummy text file in memory
    fake_file = io.BytesIO(b"dummy text content")
    files = {"file": ("test.txt", fake_file, "text/plain")}

    response = client.post("/upload-master/", files=files)
    assert response.status_code == 400
    assert response.json()["detail"] == "Only Excel files (.xlsx, .xls) are allowed."


def test_upload_master_missing_file():
    """
    Verify that making a POST request without attaching a file
    returns HTTP 422 Unprocessable Entity.
    """
    response = client.post("/upload-master/")
    assert response.status_code == 422