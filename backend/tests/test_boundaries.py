from concurrent.futures import ThreadPoolExecutor
from time import monotonic, sleep

import pytest

from test_acceptance import bookings, event_data, event_ids, publish, race, scores


def test_authentication_and_csrf_are_enforced(db, browser, campus):
    browser.get("/auth/me", expected=401)
    browser.get("/canteens", expected=401)
    user = {"username": "  Bob  ", "nickname": "小贝", "password": "Dining123!"}
    browser.request("POST", "/auth/register", user, expected=403, token=False)
    assert db.query("SELECT username FROM users WHERE username = %s", ("Bob",)) == []

    registered = browser.register(user["username"])
    assert registered["username"] == "Bob"
    browser.request("POST", "/auth/register", user, expected=409)
    browser.register("bob")
    browser.request(
        "POST", "/auth/login", {"username": "BOB", "password": user["password"]}, expected=401
    )
    browser.request(
        "POST", "/auth/login", {"username": "Bob", "password": "incorrect"}, expected=401
    )
    assert browser.login(" Bob ")["user_id"] == registered["user_id"]
    assert "password_hash" not in browser.get("/auth/me")
    assert {row["canteen_id"] for row in browser.get("/canteens")} == {campus.north, campus.south}
    assert {row["stall_id"] for row in browser.get(f"/stalls?canteen_id={campus.south}")} == {
        campus.casserole
    }
    assert len(browser.get("/taste-tags")) == 6
    browser.request("POST", "/auth/logout", expected=403, token=False)
    assert browser.get("/auth/me")["user_id"] == registered["user_id"]

    payload = event_data("不应发布", campus.qinghe, "12:00", 2)
    browser.request("POST", "/events", payload, expected=403, token=False)
    good_token = browser.token
    browser.token = "invalid-token"
    browser.request("POST", "/events", payload, expected=403)
    browser.token = good_token
    assert browser.get("/events") == []

    browser.request("POST", "/auth/logout", expected=204)
    browser.get("/auth/me", expected=401)
    browser.refresh_token()
    browser.request("POST", "/events", payload, expected=401)


def test_app_connections_use_required_mysql_session_settings(app, browser, campus):
    settings = []

    def inspect(connection):
        with connection.cursor(dictionary=True) as cursor:
            cursor.execute(
                "SELECT @@SESSION.time_zone AS time_zone, @@SESSION.sql_mode AS sql_mode, "
                "@@SESSION.transaction_isolation AS isolation_level"
            )
            settings.append(cursor.fetchone())

    app.config["DB_SESSION_SETUP"] = inspect
    browser.login("alice")
    assert settings
    for connection in settings:
        assert connection["time_zone"] == "+08:00"
        assert connection["isolation_level"] == "REPEATABLE-READ"
        assert "STRICT_TRANS_TABLES" in connection["sql_mode"].split(",")


def test_publish_rolls_back_event_host_booking_and_tags_on_database_error(db, campus, members):
    alice = members["alice"]
    payload = event_data("事务回滚局", campus.qinghe, "12:50", 2, (campus.mild, campus.vegetarian))
    db.write(
        "CREATE TRIGGER integration_fail_event_tag BEFORE INSERT ON event_taste_tags "
        "FOR EACH ROW BEGIN IF NEW.tag_id = %s THEN "
        "SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'integration test tag insert failure'; "
        "END IF; END",
        (campus.vegetarian,),
    )
    try:
        response = alice.request("POST", "/events", payload, expected=500)
        assert "integration test tag insert failure" not in response["error"]["message"]
        assert db.query("SELECT event_id FROM dining_events") == []
        assert db.query("SELECT event_id FROM registrations") == []
        assert db.query("SELECT event_id FROM event_taste_tags") == []
        assert alice.get("/events") == []
    finally:
        db.write("DROP TRIGGER integration_fail_event_tag")

    created = publish(alice, payload)
    assert created["joined_count"] == 1
    assert created["tag_ids"] == [campus.mild, campus.vegetarian]
    assert [row["user_id"] for row in bookings(db, created["event_id"])] == [campus.users["alice"]]


@pytest.mark.parametrize("host_change", ["cancel", "shrink"])
def test_join_and_host_write_serialize_without_overbooking(db, clock, campus, members, host_change):
    alice, bob, carol = (members[name] for name in ("alice", "bob", "carol"))
    bob.register("bob")
    bob_id = bob.login("bob")["user_id"]
    payload = event_data("并发修改的饭局", campus.qinghe, "12:10", 3, (campus.mild,))
    event_id = publish(alice, payload)["event_id"]
    bob.request("POST", f"/events/{event_id}/join")

    change = (
        (alice, "POST", f"/events/{event_id}/cancel", None)
        if host_change == "cancel"
        else (alice, "PUT", f"/events/{event_id}", {**payload, "capacity": 2})
    )
    joined, changed = race(clock, (carol, "POST", f"/events/{event_id}/join", None), change)

    result = alice.get(f"/events/{event_id}")
    db_users = [row["user_id"] for row in bookings(db, event_id) if row["registration_status"] == "JOINED"]
    expected_users = {campus.users["alice"], bob_id}
    if joined.status_code == 200:
        expected_users.add(campus.users["carol"])
    assert set(db_users) == expected_users
    assert len(db_users) == result["joined_count"] <= result["capacity"]

    if host_change == "cancel":
        assert changed.status_code == 200
        assert joined.status_code in (200, 409)
        assert result["event_status"] == "CANCELLED"
        assert result["capacity"] == 3
    else:
        assert sorted((joined.status_code, changed.status_code)) == [200, 409]
        assert result["event_status"] == "UPCOMING"
        assert result["capacity"] == len(expected_users)


def test_waiting_for_event_lock_crosses_the_meal_deadline(db, clock, campus, members):
    alice, carol = (members[name] for name in ("alice", "carol"))
    clock.set(None)
    meal_time = db.query("SELECT CURRENT_TIMESTAMP + INTERVAL 6 SECOND AS meal_time")[0]["meal_time"]
    payload = event_data("锁等待边界", campus.qinghe, "12:00", 2)
    payload["meal_time"] = meal_time.isoformat(timespec="seconds") + "+08:00"
    event_id = publish(alice, payload)["event_id"]

    clock.clear_connections()
    with ThreadPoolExecutor(max_workers=1) as executor:
        with db.connect() as blocker, blocker.cursor() as cursor:
            blocker.start_transaction()
            cursor.execute("SELECT event_id FROM dining_events WHERE event_id = %s FOR UPDATE", (event_id,))
            assert cursor.fetchone() == (event_id,)
            waiting = executor.submit(
                carol.client.post,
                f"/api/events/{event_id}/join",
                headers={"X-CSRF-Token": carol.token},
            )
            try:
                deadline = monotonic() + 4
                while monotonic() < deadline:
                    queries = db.query("SHOW FULL PROCESSLIST")
                    if any(
                        row["Id"] in clock.connection_ids()
                        and "dining_events" in (row["Info"] or "").lower()
                        and "FOR UPDATE" in (row["Info"] or "").upper()
                        for row in queries
                    ):
                        break
                    assert not waiting.done(), "join returned before waiting for the event row lock"
                    sleep(0.02)
                else:
                    pytest.fail("did not observe the join transaction waiting for the event row lock")

                now = db.query("SELECT CURRENT_TIMESTAMP AS now_at")[0]["now_at"]
                assert now < meal_time, "join must start its lock wait before the meal"
                sleep((meal_time - now).total_seconds())
                assert db.query("SELECT CURRENT_TIMESTAMP AS now_at")[0]["now_at"] >= meal_time
            finally:
                blocker.rollback()

        response = waiting.result(timeout=10)
    assert response.status_code == 409
    assert response.get_json()["error"]["code"]
    assert [row["user_id"] for row in bookings(db, event_id)] == [campus.users["alice"]]
    assert carol.get(f"/events/{event_id}")["event_status"] == "STARTED"


def test_recommendations_limit_same_time_scores_by_event_id(campus, members):
    alice, carol = (members[name] for name in ("alice", "carol"))
    ids = [
        publish(alice, event_data(f"同一饭点 {index}", campus.qinghe, "12:00", 2))["event_id"]
        for index in range(11)
    ]
    assert scores(carol) == [(event_id, 0) for event_id in ids[:10]]
    assert scores(alice) == []


def test_preferences_replace_and_favorite_put_is_idempotent(clock, campus, members):
    alice = members["alice"]
    assert alice.get("/me/preferences") == {"preferred_slot": None, "tag_ids": []}
    preferences = {"preferred_slot": "LUNCH", "tag_ids": [campus.mild]}
    alice.request("PUT", "/me/preferences", preferences)
    alice.request("PUT", "/me/preferences", {"preferred_slot": "DINNER", "tag_ids": [4294967295]}, expected=400)
    assert alice.get("/me/preferences") == preferences
    replacement = {"preferred_slot": None, "tag_ids": [campus.vegetarian, campus.spicy]}
    alice.request("PUT", "/me/preferences", replacement)
    assert alice.get("/me/preferences") == {"preferred_slot": None, "tag_ids": sorted(replacement["tag_ids"])}
    alice.request("PUT", "/me/preferences", {"preferred_slot": None, "tag_ids": []})
    assert alice.get("/me/preferences") == {"preferred_slot": None, "tag_ids": []}

    path = f"/me/favorites/{campus.qinghe}"
    favorite = alice.request("PUT", path)
    clock.set("2030-04-08 10:00:01")
    assert alice.request("PUT", path) == favorite
    assert alice.get("/me/favorites") == [favorite]
    alice.request("DELETE", path, expected=204)
    assert alice.get("/me/favorites") == []
    assert alice.request("PUT", path)["favorited_at"] == "2030-04-08T10:00:01+08:00"


def test_exact_meal_boundary_blocks_writes_and_reviews_from_exited_participants(clock, campus, members):
    alice, carol, dave = (members[name] for name in ("alice", "carol", "dave"))
    payload = event_data("准点检查", campus.qinghe, "12:00", 4)
    event_id = publish(alice, payload)["event_id"]
    path = f"/events/{event_id}"
    carol.request("POST", f"{path}/join")
    carol.request("POST", f"{path}/leave")
    clock.set("2030-04-08 11:59:59")
    dave.request("POST", f"{path}/join")
    clock.set("2030-04-08 12:00:00")
    assert event_ids(carol.get("/events?event_status=STARTED")) == [event_id]
    assert carol.get("/events") == []
    carol.request("POST", f"{path}/join", expected=409)
    dave.request("POST", f"{path}/leave", expected=409)
    alice.request("PUT", path, {**payload, "meal_time": "2030-04-08T12:01:00+08:00"}, expected=409)
    alice.request("POST", f"{path}/cancel", expected=409)
    alice.request("DELETE", path, expected=409)
    carol.request("POST", f"{path}/reviews", {"rating": 5}, expected=403)
    alice.request("POST", f"{path}/reviews", {"rating": 1}, expected=201)
    dave.request("POST", f"{path}/reviews", {"rating": 6}, expected=400)
