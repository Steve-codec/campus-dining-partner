"""Shared input validation and API error representation."""

import re
from datetime import datetime, timedelta, timezone

from flask import request

BEIJING = timezone(timedelta(hours=8))
SLOTS = ('BREAKFAST', 'LUNCH', 'DINNER', 'LATE_NIGHT')
ID_MAX = 4_294_967_295


class ApiError(Exception):
    def __init__(self, message, status=400, code='INVALID_REQUEST'):
        super().__init__(message)
        self.status = status
        self.code = code


def json_object():
    value = request.get_json(silent=True)
    if not isinstance(value, dict):
        raise ApiError('请求必须是 JSON 对象。')
    return value


def integer(value, field, minimum, maximum, *, query=False):
    if query and isinstance(value, str) and re.fullmatch(r'[0-9]{1,10}', value):
        value = int(value)
    if type(value) is not int or not minimum <= value <= maximum:
        raise ApiError(f'{field} 必须是 {minimum} 到 {maximum} 的整数。')
    return value


def optional_id(value, field):
    if value is None:
        return None
    return integer(value, field, 1, ID_MAX, query=True)


def id_list(value, field):
    if not isinstance(value, list) or len(value) > 6:
        raise ApiError(f'{field} 必须是至多六个标签编号的列表。')
    ids = [integer(item, field, 1, ID_MAX) for item in value]
    if len(ids) != len(set(ids)):
        raise ApiError(f'{field} 不能有重复的标签编号。')
    return ids


def string(value, field, *, maximum, nullable=False):
    if nullable and (value is None or value == ''):
        return None
    if not isinstance(value, str) or len(value) > maximum or (not nullable and not value.strip(' ')):
        raise ApiError(f'{field} 必须是长度符合要求的文本（最多 {maximum} 字）。')
    try:
        value.encode('utf-8')
    except UnicodeEncodeError as error:
        raise ApiError(f'{field} 包含无效字符。') from error
    return value


def meal_datetime(value):
    if isinstance(value, str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\+08:00', value):
        try:
            parsed = datetime.fromisoformat(value)
            if parsed.year >= 1000:
                return parsed.replace(tzinfo=None)
        except ValueError:
            pass
    raise ApiError('meal_time 必须是带 +08:00 的 ISO 8601 秒级时间。')


def iso_datetime(value):
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=BEIJING)
    return value.astimezone(BEIJING).isoformat(timespec='seconds')
