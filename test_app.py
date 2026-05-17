import jwt

from app import create_app


class FakeIoClient:
    def __init__(self):
        self.readings = []

    def store_reading(self, reading):
        stored = {"id": len(self.readings) + 1, **reading}
        self.readings.append(stored)
        return stored

    def list_readings(self, user_id, limit=50):
        return {
            "readings": [
                reading for reading in self.readings
                if reading.get("user_id") == user_id
            ][:limit]
        }


def test_process_calculates_aqi_and_persists_reading():
    io_client = FakeIoClient()
    client = create_app(io_client=io_client, auth_required=False).test_client()

    response = client.post("/process", json={"pm25": 24, "co2": 800, "location": "campus"})

    assert response.status_code == 200
    assert response.json["aqi"] == 20
    assert response.json["category"] == "good"
    assert response.json["reading"]["location"] == "campus"
    assert len(io_client.readings) == 1


def test_process_rejects_invalid_payloads():
    client = create_app(io_client=FakeIoClient(), auth_required=False).test_client()

    response = client.post("/process", json={"pm25": -1, "co2": 400})

    assert response.status_code == 400
    assert "non-negative" in response.json["error"]


def test_process_requires_valid_token_when_auth_is_enabled():
    secret = "test-secret"
    io_client = FakeIoClient()
    client = create_app(io_client=io_client, auth_required=True, jwt_secret=secret).test_client()

    missing_token = client.post("/process", json={"pm25": 10, "co2": 600})
    assert missing_token.status_code == 401

    token = jwt.encode({"sub": "1", "username": "air_admin"}, secret, algorithm="HS256")
    response = client.post(
        "/process",
        json={"pm25": 10, "co2": 600},
        headers={"authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json["reading"]["user_id"] == "1"


def test_process_marks_alerts_when_threshold_is_reached():
    secret = "test-secret"
    io_client = FakeIoClient()
    client = create_app(io_client=io_client, auth_required=True, jwt_secret=secret).test_client()
    token = jwt.encode(
        {"sub": "1", "username": "air_admin", "alert_threshold": 10},
        secret,
        algorithm="HS256",
    )

    response = client.post(
        "/process",
        json={"pm25": 24, "co2": 800},
        headers={"authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json["alert_triggered"] is True
    assert response.json["reading"]["alert_threshold"] == 10
    assert "threshold" in response.json["alert_message"]


def test_history_requires_token_and_returns_user_readings():
    secret = "test-secret"
    io_client = FakeIoClient()
    io_client.readings.extend([
        {"id": 1, "user_id": "1", "aqi": 10},
        {"id": 2, "user_id": "2", "aqi": 20},
    ])
    client = create_app(io_client=io_client, auth_required=False, jwt_secret=secret).test_client()

    missing_token = client.get("/history")
    assert missing_token.status_code == 401

    token = jwt.encode({"sub": "1", "username": "air_admin"}, secret, algorithm="HS256")
    response = client.get("/history?limit=10", headers={"authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert len(response.json["readings"]) == 1
    assert response.json["readings"][0]["user_id"] == "1"
