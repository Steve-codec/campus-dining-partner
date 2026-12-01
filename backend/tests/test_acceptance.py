from concurrent.futures import ThreadPoolExecutor
from threading import Barrier


def event_data(title, stall_id, hh_mm, capacity, tags=(), description=None):
    return {
        "title": title,
        "stall_id": stall_id,
        "meal_time": f"2030-04-08T{hh_mm}:00+08:00",
        "capacity": capacity,
        "tag_ids": list(tags),
        "description": description,
    }


def publish(session, payload):
    return session.request("POST", "/events", payload, expected=201)


def event_ids(events):
    return [event["event_id"] for event in events]


def scores(session):
    return [(event["event_id"], event["match_score"]) for event in session.get("/recommendations")]


def bookings(db, event_id):
    return db.query(
        "SELECT user_id, registration_status, last_joined_at, last_exited_at "
        "FROM registrations WHERE event_id = %s ORDER BY user_id",
        (event_id,),
    )


def heatmap(session, canteen=None):
    path = "/heatmap" if canteen is None else f"/heatmap?canteen_id={canteen}"
    cells = session.get(path)
    counts = {(cell["weekday_no"], cell["hour_no"]): cell["event_count"] for cell in cells}
    assert len(cells) == 168
    assert set(counts) == {(day, hour) for day in range(1, 8) for hour in range(24)}
    return {slot: count for slot, count in counts.items() if count != 0}


def race(clock, *operations):
    gate = Barrier(len(operations))

    def start(operation):
        session, method, path, data = operation
        kwargs = {"json": data} if data is not None else {}
        gate.wait(timeout=10)
        return session.client.open(
            f"/api{path}", method=method, headers={"X-CSRF-Token": session.token}, **kwargs
        )

    clock.clear_connections()
    with ThreadPoolExecutor(max_workers=len(operations)) as executor:
        results = list(executor.map(start, operations, timeout=20))

    connections = clock.connection_ids()
    assert len(connections) == len(operations)
    assert len(set(connections)) == len(operations)
    for response in results:
        if response.status_code >= 400:
            assert response.get_json()["error"]["code"]
    return results


def test_four_students_six_events(db, clock, campus, members):
    alice, bob, carol, dave = (members[name] for name in ("alice", "bob", "carol", "dave"))

    # 1. Accounts, editing, and hard deletion with dependent rows.
    bob.register("bob")
    bob_id = bob.login("bob")["user_id"]
    historical = db.write(
        "INSERT INTO dining_events (host_user_id, stall_id, title, meal_time, capacity, created_at) "
        "VALUES (%s, %s, %s, '2030-04-07 18:00:00', 3, '2030-04-06 10:00:00')",
        (bob_id, campus.casserole, "昨日聚餐"),
    )
    assert [row["user_id"] for row in bookings(db, historical)] == [bob_id]
    assert bob.get("/me/stats") == {"initiated_count": 1, "participated_count": 1}

    tags = (campus.mild, campus.vegetarian)
    payload = event_data("清禾三人局", campus.qinghe, "12:10", 3, tags)
    created = publish(alice, payload)
    lunch = created["event_id"]
    assert created["joined_count"] == 1
    assert created["remaining_capacity"] == 2
    assert alice.get(f"/events/{lunch}")["registration_status"] == "JOINED"
    assert len(bookings(db, lunch)) == 1

    edited = {**payload, "title": "清禾三人午餐局", "description": "到清禾档口碰面"}
    alice.request("PUT", f"/events/{lunch}", edited)
    details = alice.get(f"/events/{lunch}")
    assert (details["title"], details["description"]) == ("清禾三人午餐局", "到清禾档口碰面")
    bob.request("PUT", f"/events/{lunch}", payload, expected=403)
    bob.get(f"/events/{lunch}/participants", expected=403)
    participants = alice.get(f"/events/{lunch}/participants")
    assert len(participants) == 1
    assert participants[0]["user_id"] == campus.users["alice"]
    assert participants[0]["is_host"] is True
    assert participants[0]["last_joined_at"] == "2030-04-08T10:00:00+08:00"

    temporary = publish(
        alice, event_data("临时试发局", campus.qinghe, "13:00", 2, (campus.mild,))
    )["event_id"]
    assert len(bookings(db, temporary)) == 1
    assert db.query("SELECT tag_id FROM event_taste_tags WHERE event_id = %s", (temporary,)) == [
        {"tag_id": campus.mild}
    ]
    alice.request("DELETE", f"/events/{temporary}", expected=204)
    alice.get(f"/events/{temporary}", expected=404)
    assert bookings(db, temporary) == []
    assert db.query("SELECT tag_id FROM event_taste_tags WHERE event_id = %s", (temporary,)) == []

    # 2. Combined filters, preferences, favorites, and independently calculated scores.
    second_lunch = publish(carol, event_data("清禾午餐", campus.qinghe, "12:20", 4, tags))["event_id"]
    south_lunch = publish(
        dave, event_data("南区砂锅午餐", campus.casserole, "12:30", 3, (campus.mild,))
    )["event_id"]
    late = publish(dave, event_data("南区夜宵", campus.casserole, "21:10", 3))["event_id"]
    filtered = bob.get(
        f"/events?canteen_id={campus.north}&stall_id={campus.qinghe}&meal_date=2030-04-08"
        f"&meal_slot=LUNCH&tag_id={campus.mild}&tag_id={campus.vegetarian}&event_status=UPCOMING"
    )
    assert event_ids(filtered) == [lunch, second_lunch]
    assert event_ids(bob.get(f"/events?tag_id={campus.mild}&tag_id={campus.vegetarian}")) == [
        lunch, second_lunch, south_lunch
    ]
    assert bob.get(f"/events?canteen_id={campus.north}&meal_slot=LATE_NIGHT") == []
    assert event_ids(bob.get("/events?event_status=STARTED")) == [historical]
    assert scores(bob) == [(lunch, 0), (second_lunch, 0), (south_lunch, 0), (late, 0)]
    preferences = {"preferred_slot": "LUNCH", "tag_ids": list(tags)}
    bob.request("PUT", "/me/preferences", preferences)
    assert bob.get("/me/preferences") == preferences
    bob.request("PUT", f"/me/favorites/{campus.qinghe}")
    assert scores(bob) == [(lunch, 9), (second_lunch, 9), (south_lunch, 4), (late, 0)]
    bob.request("DELETE", f"/me/favorites/{campus.qinghe}", expected=204)
    assert scores(bob) == [(lunch, 7), (second_lunch, 7), (south_lunch, 4), (late, 0)]
    bob.request("PUT", f"/me/favorites/{campus.qinghe}")
    assert scores(bob) == [(lunch, 9), (second_lunch, 9), (south_lunch, 4), (late, 0)]
    assert [favorite["stall_id"] for favorite in bob.get("/me/favorites")] == [campus.qinghe]

    # 3. Two users start together and compete for the last seat.
    assert bob.request("POST", f"/events/{lunch}/join")["remaining_capacity"] == 1
    contenders = (carol, dave)
    results = race(clock, *((member, "POST", f"/events/{lunch}/join", None) for member in contenders))
    assert sorted(response.status_code for response in results) == [200, 409]
    winner_index = [response.status_code for response in results].index(200)
    winner = contenders[winner_index]
    loser = contenders[1 - winner_index]
    full = bob.get(f"/events/{lunch}")
    assert (full["joined_count"], full["capacity"], full["remaining_capacity"]) == (3, 3, 0)
    assert lunch in event_ids(loser.get("/events"))
    assert lunch not in event_ids(loser.get("/recommendations"))
    winner_id = winner.get("/auth/me")["user_id"]
    assert {row["user_id"] for row in alice.get(f"/events/{lunch}/participants")} == {
        campus.users["alice"], bob_id, winner_id
    }
    bob.request("POST", f"/events/{lunch}/join", expected=409)
    assert [row["user_id"] for row in bookings(db, lunch)].count(bob_id) == 1
    assert len(bookings(db, lunch)) == 3
    alice.request("PUT", f"/events/{lunch}", {**edited, "capacity": 2}, expected=409)
    assert alice.get(f"/events/{lunch}")["capacity"] == 3

    # 4. Exit, rejoin, then cancel while preserving previously written records.
    alice.request("POST", f"/events/{lunch}/leave", expected=409)
    left = bob.request("POST", f"/events/{lunch}/leave")
    assert left["registration_status"] == "EXITED"
    assert left["last_joined_at"] == "2030-04-08T10:00:00+08:00"
    assert left["last_exited_at"] == "2030-04-08T10:00:00+08:00"
    winner.request("POST", f"/events/{lunch}/leave")
    assert alice.get(f"/events/{lunch}")["joined_count"] == 1
    history = next(row for row in bob.get("/me/registrations") if row["event_id"] == lunch)
    assert history["registration_status"] == "EXITED"
    assert lunch in event_ids(bob.get("/recommendations"))
    alice.request("DELETE", f"/events/{lunch}", expected=409)
    clock.set("2030-04-08 10:00:01")
    rejoined = bob.request("POST", f"/events/{lunch}/join")
    assert rejoined["registration_status"] == "JOINED"
    assert rejoined["last_joined_at"] == "2030-04-08T10:00:01+08:00"
    assert rejoined["last_exited_at"] == left["last_exited_at"]
    assert len(bookings(db, lunch)) == 3
    assert lunch not in event_ids(bob.get("/recommendations"))

    assert heatmap(bob) == {(1, 12): 3, (1, 21): 1, (7, 18): 1}
    assert heatmap(bob, campus.north) == {(1, 12): 2}
    assert heatmap(bob, campus.south) == {(1, 12): 1, (1, 21): 1, (7, 18): 1}
    before_cancel = bookings(db, lunch)
    alice.request("POST", f"/events/{lunch}/cancel")
    assert bookings(db, lunch) == before_cancel
    cancelled = bob.get(f"/events/{lunch}")
    assert (cancelled["event_status"], cancelled["registration_status"]) == ("CANCELLED", "JOINED")
    assert event_ids(bob.get("/events?event_status=CANCELLED")) == [lunch]
    loser.request("POST", f"/events/{lunch}/join", expected=409)
    bob.request("POST", f"/events/{lunch}/leave", expected=409)
    bob.request("POST", f"/events/{lunch}/reviews", {"rating": 5}, expected=409)
    assert lunch not in event_ids(loser.get("/recommendations"))
    assert heatmap(bob) == {(1, 12): 2, (1, 21): 1, (7, 18): 1}
    assert heatmap(bob, campus.north) == {(1, 12): 1}
    assert heatmap(bob, campus.south) == {(1, 12): 1, (1, 21): 1, (7, 18): 1}

    # 5. Review at the exact meal boundary and statistics based on effective bookings.
    bob.request("POST", f"/events/{second_lunch}/join")
    clock.set("2030-04-08 12:19:59")
    review = {"rating": 5, "content": "很喜欢这次聚餐"}
    assert bob.get("/me/stats") == {"initiated_count": 1, "participated_count": 1}
    bob.request("POST", f"/events/{second_lunch}/reviews", review, expected=409)
    clock.set("2030-04-08 12:20:00")
    submitted = bob.request("POST", f"/events/{second_lunch}/reviews", review, expected=201)
    assert submitted["rating"] == 5
    assert submitted["reviewed_at"] == "2030-04-08T12:20:00+08:00"
    assert bob.get(f"/events/{second_lunch}")["has_review"] is True
    bob.request("POST", f"/events/{second_lunch}/reviews", review, expected=409)
    alice.request("POST", f"/events/{second_lunch}/reviews", review, expected=403)
    assert event_ids(bob.get("/me/hosted-events")) == [historical]
    assert bob.get("/me/stats") == {"initiated_count": 1, "participated_count": 2}
    bob.request("POST", "/auth/logout", expected=204)
    bob.get("/me/registrations", expected=401)
