"""Personal history, preferences, recommendations and meal-time analytics."""

from flask import Blueprint, g, request

from .auth import require_user
from .db import query, transaction
from .events import MEAL_SLOT_SQL, STATUS_FILTERS, select_events
from .validation import ApiError, SLOTS, id_list, iso_datetime, json_object, optional_id


bp = Blueprint("features", __name__)


@bp.get("/me/hosted-events")
@require_user
def hosted_events():
    return select_events(
        g.user_id,
        predicates=("e.host_user_id = %s",),
        params=(g.user_id,),
    )


@bp.get("/me/registrations")
@require_user
def registration_history():
    return select_events(g.user_id, predicates=("r.user_id IS NOT NULL",))


@bp.get("/me/stats")
@require_user
def personal_stats():
    return query(
        """
        SELECT (
            SELECT COUNT(*) FROM dining_events AS e
            WHERE e.host_user_id = %s AND e.cancelled_at IS NULL
        ) AS initiated_count, (
            SELECT COUNT(*) FROM registrations AS r
            JOIN dining_events AS e ON e.event_id = r.event_id
            WHERE r.user_id = %s AND r.registration_status = 'JOINED'
              AND e.cancelled_at IS NULL AND e.meal_time <= CURRENT_TIMESTAMP
        ) AS participated_count
        """,
        (g.user_id, g.user_id),
    )[0]


@bp.get("/me/preferences")
@require_user
def preferences():
    rows = query(
        """
        SELECT u.preferred_slot, p.tag_id
        FROM users AS u
        LEFT JOIN user_taste_preferences AS p ON p.user_id = u.user_id
        WHERE u.user_id = %s
        ORDER BY p.tag_id
        """,
        (g.user_id,),
    )
    return {
        "preferred_slot": rows[0]["preferred_slot"],
        "tag_ids": [row["tag_id"] for row in rows if row["tag_id"] is not None],
    }


@bp.put("/me/preferences")
@require_user
def replace_preferences():
    data = json_object()
    if "preferred_slot" not in data or "tag_ids" not in data:
        raise ApiError("请同时提供偏好时段和口味标签。")
    preferred_slot = data["preferred_slot"]
    if preferred_slot is not None and preferred_slot not in SLOTS:
        raise ApiError("偏好时段无效。")
    tag_ids = sorted(id_list(data["tag_ids"], "tag_ids"))

    with transaction() as connection:
        if tag_ids:
            placeholders = ", ".join(["%s"] * len(tag_ids))
            tags = query(
                f"SELECT tag_id FROM taste_tags WHERE tag_id IN ({placeholders})",
                tuple(tag_ids),
                connection=connection,
            )
            if len(tags) != len(tag_ids):
                raise ApiError("所选口味标签不存在。", 400, "INVALID_TAG")

        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE users SET preferred_slot = %s WHERE user_id = %s",
                (preferred_slot, g.user_id),
            )
            cursor.execute("DELETE FROM user_taste_preferences WHERE user_id = %s", (g.user_id,))
            if tag_ids:
                cursor.executemany(
                    "INSERT INTO user_taste_preferences (user_id, tag_id) VALUES (%s, %s)",
                    [(g.user_id, tag_id) for tag_id in tag_ids],
                )
    return {"preferred_slot": preferred_slot, "tag_ids": tag_ids}


FAVORITES_SQL = """
    SELECT f.stall_id, s.stall_name, s.canteen_id, c.canteen_name, f.favorited_at
    FROM stall_favorites AS f
    JOIN stalls AS s ON s.stall_id = f.stall_id
    JOIN canteens AS c ON c.canteen_id = s.canteen_id
    WHERE f.user_id = %s
"""


@bp.get("/me/favorites")
@require_user
def favorites():
    rows = query(FAVORITES_SQL + " ORDER BY f.favorited_at DESC, f.stall_id", (g.user_id,))
    for row in rows:
        row["favorited_at"] = iso_datetime(row["favorited_at"])
    return rows


def _require_stall(stall_id, connection):
    optional_id(stall_id, "stall_id")
    if not query(
        "SELECT stall_id FROM stalls WHERE stall_id = %s FOR SHARE",
        (stall_id,),
        connection=connection,
    ):
        raise ApiError("档口不存在。", 404, "STALL_NOT_FOUND")


@bp.put("/me/favorites/<int:stall_id>")
@require_user
def add_favorite(stall_id):
    with transaction() as connection:
        _require_stall(stall_id, connection)
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO stall_favorites (user_id, stall_id) VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE favorited_at = stall_favorites.favorited_at
                """,
                (g.user_id, stall_id),
            )
        favorite = query(
            FAVORITES_SQL + " AND f.stall_id = %s FOR SHARE",
            (g.user_id, stall_id),
            connection=connection,
        )[0]
    favorite["favorited_at"] = iso_datetime(favorite["favorited_at"])
    return favorite


@bp.delete("/me/favorites/<int:stall_id>")
@require_user
def remove_favorite(stall_id):
    with transaction() as connection:
        _require_stall(stall_id, connection)
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM stall_favorites WHERE user_id = %s AND stall_id = %s",
                (g.user_id, stall_id),
            )
    return "", 204


@bp.get("/recommendations")
@require_user
def recommendations():
    with transaction() as connection:
        ranked_events = query(
            f"""
            WITH active_counts AS (
                SELECT event_id, COUNT(*) AS joined_count
                FROM registrations WHERE registration_status = 'JOINED' GROUP BY event_id
            ), shared_tags AS (
                SELECT et.event_id, COUNT(*) AS shared_count
                FROM event_taste_tags AS et
                JOIN user_taste_preferences AS p ON p.tag_id = et.tag_id AND p.user_id = %s
                GROUP BY et.event_id
            )
            SELECT e.event_id,
                   3 * COALESCE(t.shared_count, 0) + 2 * (f.user_id IS NOT NULL)
                   + IF(u.preferred_slot = ({MEAL_SLOT_SQL}), 1, 0) AS match_score
            FROM dining_events AS e
            JOIN users AS u ON u.user_id = %s
            LEFT JOIN active_counts AS a ON a.event_id = e.event_id
            LEFT JOIN shared_tags AS t ON t.event_id = e.event_id
            LEFT JOIN stall_favorites AS f ON f.user_id = u.user_id AND f.stall_id = e.stall_id
            WHERE {STATUS_FILTERS['UPCOMING']}
              AND COALESCE(a.joined_count, 0) < e.capacity
              AND NOT EXISTS (
                  SELECT 1 FROM registrations AS r
                  WHERE r.event_id = e.event_id AND r.user_id = u.user_id
                    AND r.registration_status = 'JOINED'
              )
            ORDER BY match_score DESC, e.meal_time, e.event_id
            LIMIT 10
            """,
            (g.user_id, g.user_id),
            connection=connection,
        )
        if not ranked_events:
            return []

        event_ids = tuple(row["event_id"] for row in ranked_events)
        placeholders = ", ".join(["%s"] * len(event_ids))
        event_rows = select_events(
            g.user_id,
            predicates=(f"e.event_id IN ({placeholders})",),
            params=event_ids,
            connection=connection,
        )

    events_by_id = {row["event_id"]: row for row in event_rows}
    return [
        {
            **events_by_id[row["event_id"]],
            # Candidate status uses the database time of the ranking query.
            "event_status": "UPCOMING",
            "match_score": int(row["match_score"]),
        }
        for row in ranked_events
    ]


@bp.get("/heatmap")
@require_user
def heatmap():
    canteen_id = optional_id(request.args.get("canteen_id"), "canteen_id")
    if canteen_id is not None and not query(
        "SELECT canteen_id FROM canteens WHERE canteen_id = %s", (canteen_id,)
    ):
        raise ApiError("食堂不存在。", 404, "CANTEEN_NOT_FOUND")

    return query(
        """
        WITH RECURSIVE weekdays AS (
            SELECT 1 AS weekday_no
            UNION ALL SELECT weekday_no + 1 FROM weekdays WHERE weekday_no < 7
        ), hours AS (
            SELECT 0 AS hour_no
            UNION ALL SELECT hour_no + 1 FROM hours WHERE hour_no < 23
        ), event_counts AS (
            SELECT WEEKDAY(e.meal_time) + 1 AS weekday_no,
                   HOUR(e.meal_time) AS hour_no, COUNT(*) AS event_count
            FROM dining_events AS e JOIN stalls AS s ON s.stall_id = e.stall_id
            WHERE e.cancelled_at IS NULL AND (%s IS NULL OR s.canteen_id = %s)
            GROUP BY WEEKDAY(e.meal_time) + 1, HOUR(e.meal_time)
        )
        SELECT w.weekday_no, h.hour_no, COALESCE(c.event_count, 0) AS event_count
        FROM weekdays AS w CROSS JOIN hours AS h
        LEFT JOIN event_counts AS c ON c.weekday_no = w.weekday_no AND c.hour_no = h.hour_no
        ORDER BY w.weekday_no, h.hour_no
        """,
        (canteen_id, canteen_id),
    )
