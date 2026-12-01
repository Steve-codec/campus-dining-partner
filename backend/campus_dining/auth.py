"""Account routes, signed cookie sessions and CSRF protection."""

import secrets
from functools import wraps

import bcrypt
from flask import Blueprint, g, jsonify, request, session
from mysql.connector import IntegrityError

from . import db
from .validation import ApiError, json_object, string

bp = Blueprint('auth', __name__)


def verify_csrf():
    if not request.path.startswith('/api/') or request.method in ('GET', 'HEAD', 'OPTIONS'):
        return
    expected = session.get('csrf_token')
    provided = request.headers.get('X-CSRF-Token', '')
    if not expected or not secrets.compare_digest(expected.encode(), provided.encode()):
        raise ApiError('请求校验已失效，请刷新后重试。', 403, 'INVALID_CSRF')


def require_user(view):
    @wraps(view)
    def authenticated(*args, **kwargs):
        user_id = session.get('user_id')
        if user_id is None:
            raise ApiError('请先登录。', 401, 'AUTH_REQUIRED')
        users = db.query('SELECT user_id, username, nickname FROM users WHERE user_id = %s', (user_id,))
        if not users:
            session.pop('user_id', None)
            raise ApiError('登录已失效，请重新登录。', 401, 'AUTH_REQUIRED')
        g.user_id = user_id
        g.current_user = users[0]
        return view(*args, **kwargs)
    return authenticated


def _credentials(payload):
    value = payload.get('username')
    username = string(value.strip(' ') if isinstance(value, str) else value, 'username', maximum=32)
    password = payload.get('password')
    if not isinstance(password, str) or not password or len(password) > 72:
        raise ApiError('密码长度须为 1 至 72 个 UTF-8 字节。')
    try:
        password = password.encode('utf-8')
    except UnicodeEncodeError as error:
        raise ApiError('密码包含无效字符。') from error
    if len(password) > 72:
        raise ApiError('密码长度须为 1 至 72 个 UTF-8 字节。')
    return username, password


@bp.get('/auth/csrf')
def csrf():
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_urlsafe(32)
    return jsonify(csrf_token=session['csrf_token'])


@bp.post('/auth/register')
def register():
    data = json_object()
    username, password = _credentials(data)
    nickname = string(data.get('nickname'), 'nickname', maximum=32)
    password_hash = bcrypt.hashpw(password, bcrypt.gensalt()).decode('ascii')
    try:
        with db.transaction() as connection, connection.cursor() as cursor:
            cursor.execute(
                'INSERT INTO users (username, nickname, password_hash) VALUES (%s, %s, %s)',
                (username, nickname, password_hash),
            )
            user_id = cursor.lastrowid
    except IntegrityError as error:
        if error.errno != 1062:
            raise
        raise ApiError('这个用户名已被注册。', 409, 'USERNAME_TAKEN') from error
    return jsonify(user_id=user_id, username=username, nickname=nickname), 201


@bp.post('/auth/login')
def login():
    username, password = _credentials(json_object())
    users = db.query(
        'SELECT user_id, username, nickname, password_hash FROM users WHERE username = %s',
        (username,),
    )
    user = users[0] if users else None
    if user is not None:
        password_hash = user.pop('password_hash')
        try:
            if bcrypt.checkpw(password, password_hash.encode('ascii')):
                session['user_id'] = user['user_id']
                return jsonify(user)
        except ValueError:
            pass
    raise ApiError('用户名或密码不正确。', 401, 'INVALID_CREDENTIALS')


@bp.post('/auth/logout')
@require_user
def logout():
    session.clear()
    return '', 204


@bp.get('/auth/me')
@require_user
def me():
    return jsonify(g.current_user)
