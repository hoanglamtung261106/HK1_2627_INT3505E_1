import time
from flask import Flask, jsonify
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)
app.json.ensure_ascii = False
metrics = PrometheusMetrics(app)


@app.route("/orders", methods=["GET", "POST"])
def orders():
    return jsonify({"id": 42, "status": "created"}), 201


@app.route("/health")
def health():
    return "ok", 200


@app.route("/slow")
def slow():
    time.sleep(0.25)
    return jsonify({"status": "slow_ok"}), 200


@app.route("/error")
def error():
    return jsonify({"error": "simulated internal error"}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
