"""Catalog reads, event views and transactional event operations."""

from datetime import date, timedelta

from flask import Blueprint, g, jsonify, request

from . import db
from .auth import require_user
from .validation import (
    ApiError, ID_MAX, SLOTS, id_list, integer, iso_datetime, json_object,
    meal_datetime, optional_id, string,
)

bp = Blueprint('events', __name__)

MEAL_SLOT_SQL = """CASE
    WHEN TIME(e.meal_time) >= '06:00:00' AND TIME(e.meal_time) < '10:00:00' THEN 'BREAKFAST'
    WHEN TIME(e.meal_time) >= '10:00:00' AND TIME(e.meal_time) < '15:00:00' THEN 'LUNCH'
    WHEN TIME(e.meal_time) >= '15:00:00' AND TIME(e.meal_time) < '21:00:00' THEN 'DINNER'
    ELSE 'LATE_NIGHT'
END"""
EVENT_STATUS_SQL = """CASE
    WHEN e.cancelled_at IS NOT NULL THEN 'CANCELLED'
    WHEN e.meal_time > CURRENT_TIMESTAMP THEN 'UPCOMING'
    ELSE 'STARTED'
END"""
EVENT_STATUSES = ('UPCOMING', 'STARTED', 'CANCELLED')
STATUS_FILTERS = {
    'UPCOMING': 'e.cancelled_at IS NULL AND e.meal_time > CURRENT_TIMESTAMP',
    'STARTED': 'e.cancelled_at IS NULL AND e.meal_time <= CURRENT_TIMESTAMP',
    'CANCELLED': 'e.cancelled_at IS NOT NULL',
}


def select_events(user_id, *, predicates=(), params=(), event_order='e.meal_time, e.event_id', connection=None):
    where = ' WHERE ' + ' AND '.join(f'({predicate})' for predicate in predicates) if predicates else ''
    rows = db.query(f"""
        SELECT e.event_id, e.host_user_id, h.nickname AS host_nickname,
               e.stall_id, s.stall_name, c.canteen_id, c.canteen_name,
               e.title, e.meal_time, e.capacity, e.description,
               {EVENT_STATUS_SQL} AS event_status, {MEAL_SLOT_SQL} AS meal_slot,
               (SELECT COUNT(*) FROM registrations AS joined
                WHERE joined.event_id = e.event_id AND joined.registration_status = 'JOINED') AS joined_count,
               (SELECT GROUP_CONCAT(t.tag_id ORDER BY t.tag_id) FROM event_taste_tags AS t
                WHERE t.event_id = e.event_id) AS tags,
               r.registration_status, r.last_joined_at, r.last_exited_at,
               v.user_id IS NOT NULL AS has_review,
               (e.host_user_id = r.user_id AND e.cancelled_at IS NULL AND e.meal_time > CURRENT_TIMESTAMP
                AND NOT EXISTS (SELECT 1 FROM registrations AS other
                                WHERE other.event_id = e.event_id AND other.user_id <> e.host_user_id)) AS can_delete
        FROM dining_events AS e
        JOIN users AS h ON h.user_id = e.host_user_id
        JOIN stalls AS s ON s.stall_id = e.stall_id
        JOIN canteens AS c ON c.canteen_id = s.canteen_id
        LEFT JOIN registrations AS r ON r.event_id = e.event_id AND r.user_id = %s
        LEFT JOIN event_reviews AS v ON v.event_id = r.event_id AND v.user_id = r.user_id
        {where} ORDER BY {event_order}
    """, (user_id, *params), connection=connection)
    for row in rows:
        row['remaining_capacity'] = row['capacity'] - row['joined_count']
        row['tag_ids'] = [int(tag_id) for tag_id in (row.pop('tags') or '').split(',') if tag_id]
        for key in ('meal_time', 'last_joined_at', 'last_exited_at'):
            row[key] = iso_datetime(row[key])
        for key in ('has_review', 'can_delete'):
            row[key] = bool(row[key])
    return rows


def _not_found():
    return ApiError('找不到此饭局。', 404, 'EVENT_NOT_FOUND')


def _event_snapshot(event_id, *, connection=None):
    rows = select_events(g.user_id, predicates=('e.event_id = %s',), params=(event_id,), connection=connection)
    if not rows:
        raise _not_found()
    return rows[0]


def _event_inputs():
    data = json_object()
    fields = (
        string(data.get('title'), 'title', maximum=100),
        integer(data.get('stall_id'), 'stall_id', 1, ID_MAX),
        meal_datetime(data.get('meal_time')),
        integer(data.get('capacity'), 'capacity', 2, 65535),
        string(data.get('description'), 'description', maximum=500, nullable=True),
    )
    return fields, id_list(data.get('tag_ids', []), 'tag_ids')


def _validate_catalogs(connection, stall_id, tags):
    if not db.query('SELECT stall_id FROM stalls WHERE stall_id = %s', (stall_id,), connection=connection):
        raise ApiError('所选档口不存在。', 404, 'STALL_NOT_FOUND')
    if tags:
        placeholders = ', '.join(['%s'] * len(tags))
        rows = db.query(f'SELECT tag_id FROM taste_tags WHERE tag_id IN ({placeholders})', tags, connection=connection)
        if len(rows) != len(tags):
            raise ApiError('部分所选标签不存在。', 400, 'INVALID_TAG')


def _insert_tags(cursor, event_id, tags):
    if tags:
        cursor.executemany('INSERT INTO event_taste_tags (event_id, tag_id) VALUES (%s, %s)',
                           [(event_id, tag_id) for tag_id in tags])


def _now(connection):
    return db.query('SELECT CURRENT_TIMESTAMP AS now_at', connection=connection)[0]['now_at']


def _locked_event(connection, event_id):
    rows = db.query(
        'SELECT event_id, host_user_id, meal_time, capacity, cancelled_at FROM dining_events WHERE event_id = %s FOR UPDATE',
        (event_id,), connection=connection,
    )
    if not rows:
        raise _not_found()
    return rows[0], _now(connection)


def _registrations(connection, event_id):
    rows = db.query(
        'SELECT user_id, registration_status FROM registrations WHERE event_id = %s FOR UPDATE',
        (event_id,), connection=connection,
    )
    return {row['user_id']: row['registration_status'] for row in rows}


def _host_only(event):
    if event['host_user_id'] != g.user_id:
        raise ApiError('只有饭局发起人可以执行此操作。', 403, 'HOST_REQUIRED')


def _upcoming(event, now):
    if event['cancelled_at'] is not None or event['meal_time'] <= now:
        raise ApiError('此饭局已经开始或已取消。', 409, 'EVENT_NOT_UPCOMING')


def _future(meal_time, now):
    if meal_time <= now:
        raise ApiError('计划就餐时间必须晚于当前时间。', 400, 'MEAL_TIME_IN_PAST')


@bp.get('/canteens')
@require_user
def canteens():
    return jsonify(db.query('SELECT canteen_id, canteen_name FROM canteens ORDER BY canteen_id'))


@bp.get('/stalls')
@require_user
def stalls():
    canteen_id = optional_id(request.args.get('canteen_id'), 'canteen_id')
    statement = 'SELECT stall_id, canteen_id, stall_name FROM stalls'
    if canteen_id is not None:
        return jsonify(db.query(statement + ' WHERE canteen_id = %s ORDER BY stall_id', (canteen_id,)))
    return jsonify(db.query(statement + ' ORDER BY stall_id'))


@bp.get('/taste-tags')
@require_user
def taste_tags():
    return jsonify(db.query('SELECT tag_id, tag_name FROM taste_tags ORDER BY tag_id'))


@bp.get('/events')
@require_user
def list_events():
    state = request.args.get('event_status', 'UPCOMING')
    if state not in EVENT_STATUSES:
        raise ApiError('event_status 不受支持。')
    predicates = [STATUS_FILTERS[state]]
    params = []
    for field in ('canteen_id', 'stall_id'):
        value = optional_id(request.args.get(field), field)
        if value is not None:
            predicates.append(f's.{field} = %s')
            params.append(value)
    value = request.args.get('meal_date')
    if value is not None:
        try:
            day = date.fromisoformat(value)
            if day.isoformat() != value or day.year < 1000:
                raise ValueError
        except ValueError as error:
            raise ApiError('meal_date 必须是 YYYY-MM-DD 日期。') from error
        predicates.append('e.meal_time >= %s')
        params.append(day)
        if day < date.max:
            predicates.append('e.meal_time < %s')
            params.append(day + timedelta(days=1))
    slot = request.args.get('meal_slot')
    if slot is not None:
        if slot not in SLOTS:
            raise ApiError('meal_slot 不受支持。')
        predicates.append(f'{MEAL_SLOT_SQL} = %s')
        params.append(slot)
    tag_ids = {optional_id(item, 'tag_id') for item in request.args.getlist('tag_id')}
    if tag_ids:
        placeholders = ', '.join(['%s'] * len(tag_ids))
        predicates.append(f'EXISTS (SELECT 1 FROM event_taste_tags AS ft WHERE ft.event_id = e.event_id AND ft.tag_id IN ({placeholders}))')
        params.extend(sorted(tag_ids))
    return jsonify(select_events(g.user_id, predicates=predicates, params=params))


@bp.get('/events/<int:event_id>')
@require_user
def detail(event_id):
    integer(event_id, 'event_id', 1, ID_MAX)
    return jsonify(_event_snapshot(event_id))


@bp.post('/events')
@require_user
def create_event():
    fields, tags = _event_inputs()
    with db.transaction() as connection, connection.cursor() as cursor:
        now = _now(connection)
        _future(fields[2], now)
        _validate_catalogs(connection, fields[1], tags)
        cursor.execute("""
            INSERT INTO dining_events (title, stall_id, meal_time, capacity, description, host_user_id, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (*fields, g.user_id, now))
        event_id = cursor.lastrowid
        _insert_tags(cursor, event_id, tags)
        result = _event_snapshot(event_id, connection=connection)
    return jsonify(result), 201


@bp.put('/events/<int:event_id>')
@require_user
def update_event(event_id):
    integer(event_id, 'event_id', 1, ID_MAX)
    fields, tags = _event_inputs()
    with db.transaction() as connection, connection.cursor() as cursor:
        event, now = _locked_event(connection, event_id)
        _host_only(event)
        _upcoming(event, now)
        _future(fields[2], now)
        registrations = _registrations(connection, event_id)
        if sum(status == 'JOINED' for status in registrations.values()) > fields[3]:
            raise ApiError('新人数上限不能小于当前报名人数。', 409, 'CAPACITY_BELOW_JOINED')
        _validate_catalogs(connection, fields[1], tags)
        cursor.execute("""
            UPDATE dining_events SET title = %s, stall_id = %s, meal_time = %s, capacity = %s, description = %s
            WHERE event_id = %s
        """, (*fields, event_id))
        cursor.execute('DELETE FROM event_taste_tags WHERE event_id = %s', (event_id,))
        _insert_tags(cursor, event_id, tags)
        result = _event_snapshot(event_id, connection=connection)
    return jsonify(result)


@bp.delete('/events/<int:event_id>')
@require_user
def delete_event(event_id):
    integer(event_id, 'event_id', 1, ID_MAX)
    with db.transaction() as connection, connection.cursor() as cursor:
        event, now = _locked_event(connection, event_id)
        _host_only(event)
        _upcoming(event, now)
        registrations = _registrations(connection, event_id)
        if any(user_id != g.user_id for user_id in registrations):
            raise ApiError('已有其他用户报名过，请取消饭局。', 409, 'EVENT_HAS_REGISTRATION_HISTORY')
        cursor.execute('DELETE FROM event_taste_tags WHERE event_id = %s', (event_id,))
        cursor.execute('DELETE FROM registrations WHERE event_id = %s', (event_id,))
        cursor.execute('DELETE FROM dining_events WHERE event_id = %s', (event_id,))
    return '', 204


@bp.post('/events/<int:event_id>/cancel')
@require_user
def cancel_event(event_id):
    integer(event_id, 'event_id', 1, ID_MAX)
    with db.transaction() as connection, connection.cursor() as cursor:
        event, now = _locked_event(connection, event_id)
        _host_only(event)
        _upcoming(event, now)
        cursor.execute('UPDATE dining_events SET cancelled_at = %s WHERE event_id = %s', (now, event_id))
        result = _event_snapshot(event_id, connection=connection)
    return jsonify(result)


@bp.post('/events/<int:event_id>/join')
@require_user
def join_event(event_id):
    integer(event_id, 'event_id', 1, ID_MAX)
    with db.transaction() as connection, connection.cursor() as cursor:
        event, now = _locked_event(connection, event_id)
        _upcoming(event, now)
        registrations = _registrations(connection, event_id)
        state = registrations.get(g.user_id)
        if state == 'JOINED':
            raise ApiError('你已报名此饭局。', 409, 'ALREADY_JOINED')
        if sum(status == 'JOINED' for status in registrations.values()) >= event['capacity']:
            raise ApiError('饭局已满员。', 409, 'EVENT_FULL')
        if state == 'EXITED':
            cursor.execute("""
                UPDATE registrations SET registration_status = 'JOINED', last_joined_at = %s
                WHERE event_id = %s AND user_id = %s
            """, (now, event_id, g.user_id))
        else:
            cursor.execute('INSERT INTO registrations (event_id, user_id, last_joined_at) VALUES (%s, %s, %s)',
                           (event_id, g.user_id, now))
        result = _event_snapshot(event_id, connection=connection)
    return jsonify(result)


@bp.post('/events/<int:event_id>/leave')
@require_user
def leave_event(event_id):
    integer(event_id, 'event_id', 1, ID_MAX)
    with db.transaction() as connection, connection.cursor() as cursor:
        event, now = _locked_event(connection, event_id)
        _upcoming(event, now)
        if event['host_user_id'] == g.user_id:
            raise ApiError('发起人不能退出自己发起的饭局。', 409, 'HOST_CANNOT_LEAVE')
        registrations = _registrations(connection, event_id)
        if registrations.get(g.user_id) != 'JOINED':
            raise ApiError('你没有正在生效的报名。', 409, 'NOT_JOINED')
        cursor.execute("""
            UPDATE registrations SET registration_status = 'EXITED', last_exited_at = %s
            WHERE event_id = %s AND user_id = %s
        """, (now, event_id, g.user_id))
        result = _event_snapshot(event_id, connection=connection)
    return jsonify(result)


@bp.get('/events/<int:event_id>/participants')
@require_user
def participants(event_id):
    integer(event_id, 'event_id', 1, ID_MAX)
    with db.transaction() as connection:
        events = db.query('SELECT host_user_id FROM dining_events WHERE event_id = %s', (event_id,), connection=connection)
        if not events:
            raise _not_found()
        _host_only(events[0])
        rows = db.query("""
            SELECT u.user_id, u.nickname, r.last_joined_at, u.user_id = %s AS is_host
            FROM registrations AS r JOIN users AS u ON u.user_id = r.user_id
            WHERE r.event_id = %s AND r.registration_status = 'JOINED'
            ORDER BY is_host DESC, r.last_joined_at, u.user_id
        """, (g.user_id, event_id), connection=connection)
    for row in rows:
        row['last_joined_at'] = iso_datetime(row['last_joined_at'])
        row['is_host'] = bool(row['is_host'])
    return jsonify(rows)


@bp.post('/events/<int:event_id>/reviews')
@require_user
def review(event_id):
    integer(event_id, 'event_id', 1, ID_MAX)
    data = json_object()
    rating = integer(data.get('rating'), 'rating', 1, 5)
    content = string(data.get('content'), 'content', maximum=500, nullable=True)
    with db.transaction() as connection, connection.cursor() as cursor:
        event, now = _locked_event(connection, event_id)
        if event['cancelled_at'] is not None or event['meal_time'] > now:
            raise ApiError('只有已开始且未取消的饭局可以评价。', 409, 'EVENT_NOT_REVIEWABLE')
        registrations = _registrations(connection, event_id)
        if registrations.get(g.user_id) != 'JOINED':
            raise ApiError('只有已报名的用户可以评价。', 403, 'REVIEW_REQUIRES_JOIN')
        if db.query('SELECT 1 FROM event_reviews WHERE event_id = %s AND user_id = %s',
                    (event_id, g.user_id), connection=connection):
            raise ApiError('你已评价过这个饭局。', 409, 'ALREADY_REVIEWED')
        cursor.execute("""
            INSERT INTO event_reviews (event_id, user_id, rating, content, reviewed_at)
            VALUES (%s, %s, %s, %s, %s)
        """, (event_id, g.user_id, rating, content, now))
    return jsonify(event_id=event_id, user_id=g.user_id, rating=rating, content=content, reviewed_at=iso_datetime(now)), 201
