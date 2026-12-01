import os
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from threading import Lock

import pytest


TABLES = (
    "event_reviews",
    "event_taste_tags",
    "registrations",
    "dining_events",
    "stall_favorites",
    "user_taste_preferences",
    "taste_tags",
    "stalls",
    "canteens",
    "users",
)
SEED_PASSWORD = "Dining123!"
SEED_HASH = "$2y$10$sY.KBP0nTZH32RE0WQngP.ndsvM3deoFO9tIf2biWRDYx1wNvVQVO"


class Database:
    def __init__(self, settings):
        self.settings = settings

    @contextmanager
    def connect(self):
        from mysql.connector import connect

        connection = connect(**self.settings, autocommit=True, connection_timeout=5)
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET time_zone = '+08:00'")
            yield connection
        finally:
            connection.close()

    def query(self, sql, params=()):
        with self.connect() as connection, connection.cursor(dictionary=True) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()

    def write(self, sql, params=()):
        with self.connect() as connection, connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.lastrowid


class DatabaseClock:
    def __init__(self):
        self._lock = Lock()
        self._at = None
        self._connections = []
        self.set("2030-04-08 10:00:00")

    def set(self, at):
        with self._lock:
            self._at = datetime.fromisoformat(at) if at is not None else None

    def clear_connections(self):
        with self._lock:
            self._connections.clear()

    def connection_ids(self):
        with self._lock:
            return list(self._connections)

    def configure_connection(self, connection):
        with self._lock:
            at = self._at
            self._connections.append(connection.connection_id)

        if at is not None:
            with connection.cursor() as cursor:
                cursor.execute("SET timestamp = UNIX_TIMESTAMP(%s)", (at,))


class BrowserSession:
    def __init__(self, app):
        self.client = app.test_client()
        self.refresh_token()

    def refresh_token(self):
        self.token = self.get("/auth/csrf")["csrf_token"]

    def request(self, method, path, data=None, expected=200, *, token=True):
        kwargs = {"headers": {"X-CSRF-Token": self.token}} if token else {}
        if data is not None:
            kwargs["json"] = data

        response = self.client.open(f"/api{path}", method=method, **kwargs)
        assert response.status_code == expected, (
            f"{method} {path} returned {response.status_code}, expected {expected}: "
            f"{response.get_data(as_text=True)}"
        )
        if expected == 204:
            assert response.data == b""
            return None

        body = response.get_json()
        if expected >= 400:
            assert body["error"]["code"] and body["error"]["message"]
        return body

    def get(self, path, expected=200):
        return self.request("GET", path, expected=expected, token=False)

    def login(self, username, password=SEED_PASSWORD):
        self.request("POST", "/auth/login", {"username": username, "password": password})
        self.refresh_token()
        return self.get("/auth/me")

    def register(self, username, nickname="小贝", password=SEED_PASSWORD):
        return self.request(
            "POST",
            "/auth/register",
            {"username": username, "nickname": nickname, "password": password},
            expected=201,
        )


@dataclass(frozen=True)
class Campus:
    north: int
    south: int
    qinghe: int
    casserole: int
    mild: int
    vegetarian: int
    spicy: int
    users: dict[str, int]


@pytest.fixture(scope="session")
def mysql_settings():
    if os.getenv("RUN_MYSQL_INTEGRATION") != "1":
        pytest.skip("set RUN_MYSQL_INTEGRATION=1 to use a schema-only MySQL test database")

    names = ("host", "port", "user", "password", "database")
    missing = [f"MYSQL_{name.upper()}" for name in names if not os.getenv(f"MYSQL_{name.upper()}")]
    if missing:
        pytest.fail(f"missing MySQL test settings: {', '.join(missing)}")

    settings = {name: os.environ[f"MYSQL_{name.upper()}"] for name in names}
    settings["port"] = int(settings["port"])
    db = Database(settings)
    with db.connect() as connection, connection.cursor() as cursor:
        for table in TABLES:
            cursor.execute(f"SELECT 1 FROM `{table}` LIMIT 1")
            if cursor.fetchone() is not None:
                pytest.fail("integration tests require an empty schema initialized with database/schema.sql")
    return settings


@pytest.fixture
def db(mysql_settings):
    database = Database(mysql_settings)
    yield database
    with database.connect() as connection, connection.cursor() as cursor:
        for table in TABLES:
            cursor.execute(f"DELETE FROM `{table}`")


@pytest.fixture
def clock():
    return DatabaseClock()


@pytest.fixture
def app(db, clock):
    from campus_dining import create_app

    return create_app(
        {
            **{f"MYSQL_{key.upper()}": value for key, value in db.settings.items()},
            "SECRET_KEY": "campus-dining-integration-test-key",
            "TESTING": True,
            "DB_SESSION_SETUP": clock.configure_connection,
        }
    )


@pytest.fixture
def browser(app):
    return BrowserSession(app)


@pytest.fixture
def campus(db):
    north = db.write("INSERT INTO canteens (canteen_name) VALUES (%s)", ("北区食堂",))
    south = db.write("INSERT INTO canteens (canteen_name) VALUES (%s)", ("南区食堂",))
    qinghe = db.write(
        "INSERT INTO stalls (canteen_id, stall_name) VALUES (%s, %s)", (north, "清禾")
    )
    casserole = db.write(
        "INSERT INTO stalls (canteen_id, stall_name) VALUES (%s, %s)", (south, "砂锅")
    )
    tags = {
        name: db.write("INSERT INTO taste_tags (tag_name) VALUES (%s)", (name,))
        for name in ("清淡", "香辣", "麻辣", "甜口", "咸鲜", "素食")
    }
    users = {
        username: db.write(
            "INSERT INTO users (username, nickname, password_hash, created_at) "
            "VALUES (%s, %s, %s, '2030-04-01 09:00:00')",
            (username, nickname, SEED_HASH),
        )
        for username, nickname in (("alice", "小安"), ("carol", "小陈"), ("dave", "小邓"))
    }
    return Campus(north, south, qinghe, casserole, tags["清淡"], tags["素食"], tags["香辣"], users)


@pytest.fixture
def members(app, campus):
    sessions = {username: BrowserSession(app) for username in ("alice", "bob", "carol", "dave")}
    for username in campus.users:
        assert sessions[username].login(username)["user_id"] == campus.users[username]
    return sessions
