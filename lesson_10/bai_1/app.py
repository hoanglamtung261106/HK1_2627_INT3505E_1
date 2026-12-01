from flask import Flask, jsonify, request

app = Flask(__name__)
app.json.ensure_ascii = False

ITEMS = [{"id": 1, "name": "SOA Book"}]


@app.get("/healthz")
def healthz():
    return jsonify(status="ok"), 200


@app.get("/readyz")
def readyz():
    return jsonify(status="ready"), 200


@app.get("/items")
def list_items():
    return jsonify(ITEMS), 200


@app.post("/items")
def create_item():
    data = request.get_json(silent=True) or {}
    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        return jsonify(error="invalid name"), 400
    item = {"id": len(ITEMS) + 1, "name": name.strip()}
    ITEMS.append(item)
    return jsonify(item), 201


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
