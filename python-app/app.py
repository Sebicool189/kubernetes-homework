import os
import time
import socket
import math
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, jsonify, request
import requests

app = Flask(__name__)
APP_VERSION = "1.0"


def calculate_primes(duration_seconds):
    start_time = time.time()
    count = 0
    num = 2
    while time.time() - start_time < duration_seconds:
        is_prime = True
        limit = int(math.isqrt(num))
        for i in range(2, limit + 1):
            if num % i == 0:
                is_prime = False
                break
        if is_prime:
            count += 1
        num += 1
    elapsed = round(time.time() - start_time, 2)
    return count, elapsed


@app.route("/api/message", methods=["GET"])
def get_message():
    return jsonify({
        "message": "Hello from Python!",
        "application": "Kubernetes homework"
    })


@app.route("/api/info", methods=["GET"])
def get_info():
    return jsonify({
        "hostname": socket.gethostname(),
        "version": APP_VERSION
    })


@app.route("/api/compute", methods=["GET"])
def compute():
    try:
        seconds = float(request.args.get("seconds", 2))
    except ValueError:
        seconds = 2.0
    seconds = max(0.1, min(seconds, 15.0))
    result, elapsed = calculate_primes(seconds)
    return jsonify({
        "hostname": socket.gethostname(),
        "execution_time": elapsed,
        "calculation": "prime numbers",
        "result": result
    })


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


def send_single_request(url, duration):
    try:
        resp = requests.get(f"{url}/api/compute", params={"seconds": duration}, timeout=25)
        print(f"[LOAD-GEN] Status: {resp.status_code} | Response: {resp.text.strip()}", flush=True)
    except Exception as e:
        print(f"[LOAD-GEN] Error connecting to {url}: {e}", flush=True)


def run_load_generator():
    backend_url = os.getenv("BACKEND_URL", "http://python-backend:5050")
    request_interval = float(os.getenv("REQUEST_INTERVAL", "1"))
    compute_duration = float(os.getenv("COMPUTE_DURATION", "5"))
    concurrent_requests = int(os.getenv("CONCURRENT_REQUESTS", "3"))

    print(
        f"[LOAD-GEN] Starting with BACKEND_URL={backend_url}, "
        f"REQUEST_INTERVAL={request_interval}s, "
        f"COMPUTE_DURATION={compute_duration}s, "
        f"CONCURRENT_REQUESTS={concurrent_requests}",
        flush=True
    )

    with ThreadPoolExecutor(max_workers=concurrent_requests) as executor:
        while True:
            futures = [
                executor.submit(send_single_request, backend_url, compute_duration)
                for _ in range(concurrent_requests)
            ]
            for f in futures:
                f.result()
            time.sleep(request_interval)


if __name__ == "__main__":
    mode = os.getenv("APP_MODE", "server").lower()
    if mode == "load-generator":
        run_load_generator()
    else:
        app.run(host="0.0.0.0", port=5000, threaded=True)
