from contextlib import closing
from datetime import datetime, timedelta, timezone
from functools import wraps
import os
import sqlite3

from flask import Flask, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman
import jwt


DEMO_USERS = {
    "alice": "secret123",
    "bob": "secret123",
}


def create_app(test_config=None):
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.config["DEBUG"] = False

    # (1) Secrets & config qua environment
    jwt_secret = os.environ.get(
        "JWT_SECRET", "dev-secret-key-for-lesson10-bai2-32bytes!"
    )
    db_path = os.environ.get("DATABASE_PATH", "posts.db")
    storage_uri = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    force_https = os.environ.get("FORCE_HTTPS", "false").lower() == "true"

    if test_config:
        app.config.update(test_config)
        jwt_secret = app.config.get("JWT_SECRET", jwt_secret)
        db_path = app.config.get("DATABASE_PATH", db_path)
        storage_uri = app.config.get("RATELIMIT_STORAGE_URI", storage_uri)
        force_https = app.config.get("FORCE_HTTPS", force_https)

    app.config["JWT_SECRET"] = jwt_secret
    app.config["DATABASE_PATH"] = db_path

    # Khoi tao bang posts bang parameterized SQLite
    with closing(sqlite3.connect(app.config["DATABASE_PATH"])) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                owner TEXT NOT NULL
            )
            """
        )
        conn.commit()

    # (2) HTTPS & Security headers (Talisman)
    Talisman(
        app,
        force_https=force_https,
        strict_transport_security=True,
        content_security_policy={"default-src": "'none'"},
        frame_options="DENY",
    )

    @app.after_request
    def protect_sensitive(resp):
        if request.path.startswith("/auth") or request.path.startswith("/posts"):
            resp.cache_control.no_store = True
        return resp

    # (3) Rate-limit theo user da verify JWT hoac IP
    def client_key():
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            try:
                payload = jwt.decode(
                    token,
                    app.config["JWT_SECRET"],
                    algorithms=["HS256"],
                    options={"require": ["sub", "exp"]},
                )
                return "u:" + str(payload["sub"])
            except (jwt.PyJWTError, KeyError):
                pass
        return "ip:" + get_remote_address()

    limiter = Limiter(
        key_func=client_key,
        app=app,
        storage_uri=storage_uri,
        default_limits=["200/hour", "50/minute"],
        headers_enabled=True,
    )

    @app.errorhandler(429)
    def too_many(exc):
        return jsonify(error="too many requests"), 429

    # (4) Decorator verify JWT (chu ky, exp, sub)
    def jwt_required(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                return jsonify(err="missing token"), 401
            token = auth_header[7:]
            try:
                g.user = jwt.decode(
                    token,
                    app.config["JWT_SECRET"],
                    algorithms=["HS256"],
                    options={"require": ["sub", "exp"]},
                )
            except jwt.PyJWTError:
                return jsonify(err="invalid token"), 401
            return fn(*args, **kwargs)

        return wrapper

    def get_db():
        return sqlite3.connect(app.config["DATABASE_PATH"])

    @app.post("/auth/login")
    @limiter.limit("5/minute", key_func=get_remote_address)
    def login():
        body = request.get_json(silent=True) or {}
        username = body.get("username")
        password = body.get("password")
        if not isinstance(username, str) or not isinstance(password, str):
            return jsonify(err="username and password must be strings"), 400
        if DEMO_USERS.get(username) != password:
            return jsonify(err="invalid credentials"), 401
        now = datetime.now(timezone.utc)
        token = jwt.encode(
            {"sub": username, "iat": now, "exp": now + timedelta(minutes=15)},
            app.config["JWT_SECRET"],
            algorithm="HS256",
        )
        return jsonify(access_token=token, token_type="Bearer"), 200

    @app.get("/posts")
    def list_posts():
        with closing(get_db()) as conn:
            rows = conn.execute(
                "SELECT id, title, content, owner FROM posts ORDER BY id"
            ).fetchall()
        return jsonify(
            [{"id": r[0], "title": r[1], "content": r[2], "owner": r[3]} for r in rows]
        ), 200

    @app.post("/posts")
    @limiter.limit("10/minute")
    @jwt_required
    def create_post():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(err="expected JSON object"), 400
        title = body.get("title")
        content = body.get("content")
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
            return jsonify(err="invalid title (1..100 chars)"), 400
        if not isinstance(content, str) or not 1 <= len(content.strip()) <= 500:
            return jsonify(err="invalid content (1..500 chars)"), 400

        owner = str(g.user["sub"])
        with closing(get_db()) as conn:
            cur = conn.execute(
                "INSERT INTO posts (title, content, owner) VALUES (?, ?, ?)",
                (title.strip(), content.strip(), owner),
            )
            conn.commit()
            post_id = cur.lastrowid
        return jsonify(
            id=post_id, title=title.strip(), content=content.strip(), owner=owner
        ), 201

    @app.get("/posts/<int:pid>")
    @jwt_required
    def get_post(pid):
        with closing(get_db()) as conn:
            row = conn.execute(
                "SELECT id, title, content, owner FROM posts WHERE id = ?",
                (pid,),
            ).fetchone()
        if row is None:
            return jsonify(err="post not found"), 404
        return jsonify(id=row[0], title=row[1], content=row[2], owner=row[3]), 200

    @app.delete("/posts/<int:pid>")
    @jwt_required
    def delete_post(pid):
        with closing(get_db()) as conn:
            row = conn.execute(
                "SELECT owner FROM posts WHERE id = ?", (pid,)
            ).fetchone()
            if row is None:
                return jsonify(err="post not found"), 404
            if row[0] != str(g.user["sub"]):
                return jsonify(err="forbidden"), 403
            conn.execute("DELETE FROM posts WHERE id = ?", (pid,))
            conn.commit()
        return "", 204

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
