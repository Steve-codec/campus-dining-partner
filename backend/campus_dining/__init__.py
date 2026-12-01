"""Flask application factory for the campus dining API and Vue build."""

import mimetypes
import os
import secrets
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory
from mysql.connector import Error as MySQLError
from werkzeug.exceptions import HTTPException
from werkzeug.security import safe_join

from . import auth, db, events, features
from .validation import ApiError


def create_app(config=None):
    mimetypes.add_type('image/webp', '.webp')
    app = Flask(__name__, static_folder=None)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get('SECRET_KEY') or secrets.token_hex(32),
        MYSQL_HOST=os.environ.get('MYSQL_HOST', '127.0.0.1'),
        MYSQL_PORT=os.environ.get('MYSQL_PORT', '3306'),
        MYSQL_USER=os.environ.get('MYSQL_USER', 'campus_dining'),
        MYSQL_PASSWORD=os.environ.get('MYSQL_PASSWORD', ''),
        MYSQL_DATABASE=os.environ.get('MYSQL_DATABASE', 'campus_dining_partner'),
        APP_STATIC_DIR=os.environ.get('APP_STATIC_DIR') or Path(__file__).resolve().parents[2] / 'frontend' / 'dist',
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        MAX_CONTENT_LENGTH=128 * 1024,
    )
    if config is not None:
        app.config.update(config)
    app.config['APP_STATIC_DIR'] = Path(app.config['APP_STATIC_DIR']).resolve()

    app.teardown_appcontext(db.close_db)
    app.before_request(auth.verify_csrf)
    for blueprint in (auth.bp, events.bp, features.bp):
        app.register_blueprint(blueprint, url_prefix='/api')

    @app.errorhandler(ApiError)
    def api_error(error):
        return jsonify(error={'code': error.code, 'message': str(error)}), error.status

    @app.errorhandler(MySQLError)
    def mysql_error(error):
        if error.errno in (1205, 1213):
            return api_error(ApiError('本次操作与其他更新冲突，请重试。', 409, 'TRANSACTION_CONFLICT'))
        app.logger.exception('MySQL operation failed')
        return api_error(ApiError('数据库暂时无法完成请求。', 500, 'DATABASE_ERROR'))

    @app.errorhandler(HTTPException)
    def http_error(error):
        if request.path != '/api' and not request.path.startswith('/api/'):
            return error
        messages = {
            404: ('NOT_FOUND', '请求的资源不存在。'),
            405: ('METHOD_NOT_ALLOWED', '不支持此请求方法。'),
            413: ('PAYLOAD_TOO_LARGE', '请求内容过大。'),
        }
        code, message = messages.get(error.code, ('HTTP_ERROR', '请求未能完成。'))
        response = error.get_response()
        response.set_data(app.json.dumps({'error': {'code': code, 'message': message}}))
        response.content_type = 'application/json'
        return response

    @app.after_request
    def prevent_api_cache(response):
        if request.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.get('/', defaults={'path': ''})
    @app.get('/<path:path>')
    def frontend(path):
        if path == 'api' or path.startswith('api/'):
            abort(404)
        directory = app.config['APP_STATIC_DIR']
        candidate = safe_join(directory, path)
        if candidate is None:
            abort(404)
        if path and Path(candidate).is_file():
            return send_from_directory(directory, path)
        if path.startswith('assets/'):
            abort(404)
        return send_from_directory(directory, 'index.html')

    return app
