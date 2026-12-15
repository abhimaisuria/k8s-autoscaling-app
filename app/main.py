"""A small web API built to demonstrate Kubernetes features.

Endpoints:
  /         says hello and which pod answered (shows load balancing)
  /health   liveness probe: "is the process alive?"
  /ready    readiness probe: "is it ready to take traffic?"
  /metrics  numbers for Prometheus to collect
  /work     burns CPU on purpose, so the autoscaler (HPA) has a reason to add pods
"""

import os
import socket
import time

from flask import Flask, Response, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

APP_VERSION = os.getenv("APP_VERSION", "dev")
POD_NAME = os.getenv("POD_NAME", socket.gethostname())
MAX_WORK_MS = 2000  # upper limit so one request can't hog a CPU forever

# Metrics are created once, when the module loads.
REQUESTS = Counter(
    "app_requests_total", "Total HTTP requests", ["endpoint", "method", "status"]
)
LATENCY = Histogram("app_request_seconds", "Request duration in seconds", ["endpoint"])


def create_app(ready_delay_seconds=None):
    """Build the Flask app.

    ready_delay_seconds simulates a warm-up period (for example loading a cache).
    During it, /ready answers 503 so Kubernetes sends no traffic to this pod yet.
    """
    if ready_delay_seconds is None:
        ready_delay_seconds = float(os.getenv("READY_DELAY_SECONDS", "0"))

    app = Flask(__name__)
    started_at = time.monotonic()

    @app.before_request
    def start_timer():
        g.start = time.perf_counter()

    @app.after_request
    def record_metrics(response):
        # Label by route name, not raw URL, so random URLs can't create endless labels.
        endpoint = request.endpoint or "not_found"
        REQUESTS.labels(endpoint, request.method, str(response.status_code)).inc()
        LATENCY.labels(endpoint).observe(time.perf_counter() - g.start)
        return response

    @app.get("/")
    def home():
        return jsonify(message="Hi Kubernetes, from Abhi!", pod=POD_NAME, version=APP_VERSION)

    @app.get("/health")
    def health():
        return jsonify(status="alive")

    @app.get("/ready")
    def ready():
        warming_up = time.monotonic() - started_at < ready_delay_seconds
        if warming_up:
            return jsonify(status="warming up"), 503
        return jsonify(status="ready")

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)

    @app.get("/work")
    def work():
        raw = request.args.get("ms", "100")
        try:
            ms = int(raw)
        except ValueError:
            return jsonify(error="ms must be a whole number"), 400
        if ms < 0:
            return jsonify(error="ms must be 0 or more"), 400
        ms = min(ms, MAX_WORK_MS)

        # Busy loop: keeps the CPU at 100% for `ms` milliseconds.
        end = time.perf_counter() + ms / 1000
        count = 0
        while time.perf_counter() < end:
            count += 1
        return jsonify(pod=POD_NAME, worked_ms=ms, loops=count)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
