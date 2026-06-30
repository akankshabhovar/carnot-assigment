import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.data_processor import DataProcessor


@pytest.fixture
def client():
    # Setup mock data processor and inject into app state
    mock_processor = DataProcessor()
    mock_processor.vehicles = {
        "D1001": {
            "device_id": "D1001",
            "registration_no": "REG123",
            "model": "Model X",
            "region": "Kolhapur",
            "owner_type": "individual",
        },
        "D1002": {
            "device_id": "D1002",
            "registration_no": "REG456",
            "model": "Model Y",
            "region": "Sangli",
            "owner_type": "fleet",
        }
    }
    mock_processor.usage_cache = {
        "D1001": {
            "device_id": "D1001",
            "registration_no": "REG123",
            "model": "Model X",
            "region": "Kolhapur",
            "owner_type": "individual",
            "total_distance_km": 150.55,
            "active_days": 5,
            "status": "active"
        },
        "D1002": {
            "device_id": "D1002",
            "registration_no": "REG456",
            "model": "Model Y",
            "region": "Sangli",
            "owner_type": "fleet",
            "total_distance_km": 0.0,
            "active_days": 0,
            "status": "no_data"
        }
    }
    
    with TestClient(app) as c:
        c.app.state.processor = mock_processor
        yield c



def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "carnot-telematics-api"}


def test_get_vehicle_usage_success(client):
    response = client.get("/vehicles/D1001/usage")
    assert response.status_code == 200
    data = response.json()
    assert data["device_id"] == "D1001"
    assert data["total_distance_km"] == 150.55
    assert data["active_days"] == 5
    assert data["status"] == "active"


def test_get_vehicle_usage_no_data(client):
    response = client.get("/vehicles/D1002/usage")
    assert response.status_code == 200
    data = response.json()
    assert data["device_id"] == "D1002"
    assert data["total_distance_km"] == 0.0
    assert data["active_days"] == 0
    assert data["status"] == "no_data"


def test_get_vehicle_usage_not_found(client):
    response = client.get("/vehicles/D9999/usage")
    assert response.status_code == 404
    data = response.json()
    assert "detail" in data
    assert data["detail"]["error_code"] == "VEHICLE_NOT_FOUND"
    assert "D9999" in data["detail"]["message"]
    assert data["detail"]["device_id"] == "D9999"
