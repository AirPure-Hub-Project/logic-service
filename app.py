<<<<<<< HEAD
import os
from datetime import datetime, timezone

import jwt
import requests
from flask import Flask, jsonify, request


DEFAULT_IO_SERVICE_URL = os.getenv("IO_SERVICE_URL", "http://io-service:7000")
DEFAULT_JWT_SECRET = os.getenv("JWT_SECRET", "dev_secret_change_me")


class HttpIoClient:
    def __init__(self, base_url=DEFAULT_IO_SERVICE_URL, timeout=3):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def store_reading(self, reading):
        response = requests.post(f"{self.base_url}/readings", json=reading, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def list_readings(self, user_id, limit=50):
        response = requests.get(
            f"{self.base_url}/readings",
            params={"user_id": user_id, "limit": limit},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()


def calculate_aqi(pm25, co2):
    return round((pm25 * 0.5) + (co2 * 0.01), 2)


def category_for_aqi(aqi):
    if aqi < 50:
        return "good"
    if aqi < 100:
        return "moderate"
    if aqi < 150:
        return "unhealthy_sensitive"
    return "unhealthy"


def alert_for_reading(aqi, threshold):
    alert_triggered = aqi >= threshold
    message = None
    if alert_triggered:
        message = f"AQI {aqi} reached alert threshold {threshold}"
    return alert_triggered, message


def parse_alert_threshold(value):
    if value in (None, ""):
        return 100.0

    try:
        threshold = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("alert_threshold must be numeric") from exc

    if threshold <= 0:
        raise ValueError("alert_threshold must be positive")

    return threshold


def parse_sensor_payload(payload):
    if not isinstance(payload, dict):
        raise ValueError("JSON object payload is required")

    try:
        pm25 = float(payload["pm25"])
        co2 = float(payload["co2"])
    except KeyError as exc:
        raise ValueError(f"missing field: {exc.args[0]}") from exc
    except (TypeError, ValueError) as exc:
        raise ValueError("pm25 and co2 must be numeric") from exc

    if pm25 < 0 or co2 < 0:
        raise ValueError("pm25 and co2 must be non-negative")

    return pm25, co2


def authorize_request(jwt_secret):
    header = request.headers.get("authorization", "")
    parts = header.split(" ")
    if len(parts) != 2 or parts[0] != "Bearer":
        return None

    try:
        return jwt.decode(parts[1], jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def create_app(io_client=None, auth_required=None, jwt_secret=None):
    app = Flask(__name__)
    app.config["IO_CLIENT"] = io_client or HttpIoClient()
    app.config["AUTH_REQUIRED"] = (
        os.getenv("AUTH_REQUIRED", "false").lower() == "true"
        if auth_required is None
        else auth_required
    )
    app.config["JWT_SECRET"] = jwt_secret or DEFAULT_JWT_SECRET

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "logic-service"})

    @app.get("/metrics")
    def metrics():
        return "airpure_logic_service_up 1\n", 200, {"content-type": "text/plain"}

    @app.post("/process")
    def process_data():
        user = None
        if app.config["AUTH_REQUIRED"]:
            user = authorize_request(app.config["JWT_SECRET"])
            if not user:
                return jsonify({"error": "missing or invalid bearer token"}), 401

        try:
            payload = request.get_json(silent=True)
            pm25, co2 = parse_sensor_payload(payload)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        try:
            alert_threshold = parse_alert_threshold(
                user.get("alert_threshold", 100) if user else payload.get("alert_threshold", 100)
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        aqi = calculate_aqi(pm25, co2)
        alert_triggered, alert_message = alert_for_reading(aqi, alert_threshold)
        reading = {
            "pm25": pm25,
            "co2": co2,
            "aqi": aqi,
            "category": category_for_aqi(aqi),
            "location": payload.get("location", "unknown"),
            "source": payload.get("source", "api"),
            "user_id": user.get("sub") if user else None,
            "alert_threshold": alert_threshold,
            "alert_triggered": alert_triggered,
            "alert_message": alert_message,
            "processed_at": datetime.now(timezone.utc).isoformat(),
        }

        try:
            stored = app.config["IO_CLIENT"].store_reading(reading)
        except requests.RequestException as exc:
            return jsonify({"error": "failed to persist reading", "details": str(exc)}), 502

        return jsonify({
            "status": "processed",
            "aqi": aqi,
            "category": reading["category"],
            "alert_triggered": alert_triggered,
            "alert_message": alert_message,
            "reading": stored,
        })

    @app.get("/history")
    def history():
        user = authorize_request(app.config["JWT_SECRET"])
        if not user:
            return jsonify({"error": "missing or invalid bearer token"}), 401

        try:
            limit = int(request.args.get("limit", "50"))
        except ValueError:
            return jsonify({"error": "limit must be numeric"}), 400

        if limit <= 0 or limit > 500:
            return jsonify({"error": "limit must be between 1 and 500"}), 400

        try:
            history_payload = app.config["IO_CLIENT"].list_readings(user.get("sub"), limit)
        except requests.RequestException as exc:
            return jsonify({"error": "failed to load history", "details": str(exc)}), 502

        return jsonify(history_payload)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
=======
from flask import Flask, request, jsonify
app = Flask(__name__)

@app.route('/process', methods=['POST'])
def process_data():
    data = request.json
    aqi = (data.get('pm25', 0) * 0.5) + (data.get('co2', 0) * 0.01)
    return jsonify({"aqi": aqi, "status": "processed"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
>>>>>>> origin
