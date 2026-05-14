from flask import Flask, request, jsonify, send_from_directory, g, Response, stream_with_context
from flask_cors import CORS
from flask.json.provider import JSONProvider
import os
import shutil
from datetime import datetime, timedelta, timezone, date
import uuid
import logging
import re
from dotenv import load_dotenv
import json
import time
import socket
import sys
import threading
from functools import wraps
import jwt
from pymysql.err import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

base_dir = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(base_dir, '.env'), override=True)

from database import (
    save_chat_history,
    get_chat_history,
    delete_chat_history,
    save_reminder_history as db_save_reminder_history,
    get_reminder_history as db_get_reminder_history,
    delete_reminder_history as db_delete_reminder_history,
    clear_reminder_history as db_clear_reminder_history,
    get_user_by_id,
    list_users,
    get_user_by_email,
    create_user,
    update_user_login_time,
    update_user_profile,
    update_user_password,
    set_user_disabled,
    delete_user,
    get_user_theme,
    upsert_user_theme,
    delete_user_theme,
    get_user_statistics,
    get_user_recent_history,
    get_user_backup_payload,
    migrate_chat_history,
    get_bot_profile,
    update_bot_profile,
    list_change_logs,
    create_conversation,
    get_conversations,
    get_conversation,
    get_conversation_messages,
    delete_conversation,
    update_conversation_title,
)
from voice_processor import (
    get_asr_runtime_status,
    get_audio_duration_seconds,
    get_audio_volume_stats,
    prepare_audio_for_asr,
    recognize_speech,
    synthesize_speech,
)
from dialogue_manager import (
    generate_response,
    stream_generate_response,
    clear_user_context,
    normalize_chinese_text,
    should_normalize_chat_text,
)
from knowledge_base import (
    get_all_knowledge_entries,
    add_knowledge_entry,
    get_knowledge_entry,
    update_knowledge_entry,
    delete_knowledge_entry,
    search_knowledge_entries,
    get_knowledge_statistics,
    get_knowledge_revision,
    get_knowledge_file_path,
    generate_offline_knowledge_reply,
)
from event_queue import EventQueue, Event, EventType
from sse_manager import SSEManager

logger = logging.getLogger('backend')


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        base = {
            "ts": datetime.utcnow().isoformat(timespec="milliseconds") + "Z",
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        request_id = getattr(record, "request_id", None)
        if request_id:
            base["request_id"] = request_id
        user_id = getattr(record, "user_id", None)
        if user_id:
            base["user_id"] = user_id
        path = getattr(record, "path", None)
        if path:
            base["path"] = path
        method = getattr(record, "method", None)
        if method:
            base["method"] = method
        status_code = getattr(record, "status_code", None)
        if status_code is not None:
            base["status_code"] = status_code
        error_code = getattr(record, "error_code", None)
        if error_code:
            base["error_code"] = error_code
        details = getattr(record, "details", None)
        if details:
            base["details"] = details
        return json.dumps(base, ensure_ascii=False)


def setup_logging():
    root = logging.getLogger()
    if root.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    root.setLevel(logging.INFO)
    root.addHandler(handler)


setup_logging()


class CustomJSONProvider(JSONProvider):
    def dumps(self, obj, **kwargs):
        kwargs.setdefault("default", self._default_serializer)
        return json.dumps(obj, ensure_ascii=False, **kwargs)

    def loads(self, s, **kwargs):
        return json.loads(s, **kwargs)

    @staticmethod
    def _default_serializer(value):
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


app = Flask(__name__)
app.json = CustomJSONProvider(app)
CORS(app)

app.config['JSONIFY_PRETTYPRINT_REGULAR'] = True
app.config['MAX_CONTENT_LENGTH'] = int(os.getenv('MAX_UPLOAD_BYTES', str(15 * 1024 * 1024)))

base_dir = os.path.dirname(os.path.abspath(__file__))
uploads_dir = os.path.join(base_dir, 'uploads')
audios_dir = os.path.join(base_dir, 'audios')
files_dir = os.path.join(uploads_dir, 'files')
avatars_dir = os.path.join(uploads_dir, 'avatars')
assets_dir = os.path.join(base_dir, 'assets')
assets_avatars_dir = os.path.join(assets_dir, 'avatars')
user_avatars_dir = os.path.join(assets_avatars_dir, 'users')
bot_avatars_dir = os.path.join(assets_avatars_dir, 'bots')
os.makedirs(uploads_dir, exist_ok=True)
os.makedirs(audios_dir, exist_ok=True)
os.makedirs(files_dir, exist_ok=True)
os.makedirs(avatars_dir, exist_ok=True)
os.makedirs(assets_dir, exist_ok=True)
os.makedirs(assets_avatars_dir, exist_ok=True)
os.makedirs(user_avatars_dir, exist_ok=True)
os.makedirs(bot_avatars_dir, exist_ok=True)
ADMIN_USER_ID = os.getenv('ADMIN_USER_ID') or 'admin'

frontend_dist_dir = os.path.abspath(os.path.join(base_dir, '..', 'frontend', 'dist'))
frontend_index_file = os.path.join(frontend_dist_dir, 'index.html')

_USER_ID_RE = re.compile(r'^[a-zA-Z0-9][a-zA-Z0-9_\\-\\.]{1,127}$')

JWT_SECRET = os.getenv('JWT_SECRET_KEY') or 'change_me_in_production'
JWT_ALGORITHM = 'HS256'
JWT_EXPIRES_MINUTES = int(os.getenv('JWT_EXPIRES_MINUTES', '60'))

event_queue = EventQueue(max_size=1000)
sse_manager = SSEManager(event_queue)

def _push_knowledge_snapshot(user_id: str):
    entries = get_all_knowledge_entries(user_id=user_id)
    event = Event(EventType.KNOWLEDGE_UPDATED, {"entries": entries}, user_id=user_id)
    sse_manager.push_event(event)


def _ensure_port_available(host: str, port: int):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
        except OSError as exc:
            logger.error(
                'port_unavailable',
                extra={
                    'host': host,
                    'port': port,
                    'error_code': 'PORT_IN_USE',
                    'details': str(exc),
                },
            )
            sys.stderr.write(f'\n[ERROR] 端口 {port} 已被占用，无法启动服务，请关闭占用该端口的进程后重试。\n')
            sys.exit(1)


def _normalize_user_id(raw: str):
    if raw is None:
        logger.warning("user_id_normalization_failed", extra={"reason": "is_none"})
        return None
    if not isinstance(raw, str):
        logger.warning("user_id_normalization_failed", extra={"reason": "not_string", "type": str(type(raw))})
        return None
    user_id = raw.strip()
    if not user_id:
        logger.warning("user_id_normalization_failed", extra={"reason": "empty_string"})
        return None
    if not _USER_ID_RE.match(user_id):
        logger.warning("user_id_normalization_failed", extra={"reason": "regex_mismatch", "value": user_id})
        return None
    return user_id


def _is_ephemeral_runtime_user(user_id: str) -> bool:
    return isinstance(user_id, str) and user_id.startswith("user_")


def _ensure_runtime_user_exists(user_id: str):
    if not user_id:
        return
    if get_user_by_id(user_id) is not None:
        return
    if not _is_ephemeral_runtime_user(user_id):
        return
    try:
        create_user(
            user_id=user_id,
            password_hash=generate_password_hash(uuid.uuid4().hex),
            nickname="临时访客",
            disabled=True,
        )
        _log(logging.INFO, "runtime_user_auto_created", user_id=user_id)
    except IntegrityError:
        # Concurrent requests may race to create the same temporary user.
        return


def _normalize_email(raw):
    if raw is None:
        return None
    if not isinstance(raw, str):
        return None
    email = raw.strip()
    if not email:
        return None
    return email


def _parse_optional_float(raw):
    if raw is None:
        return None
    try:
        text = str(raw).strip()
        if not text:
            return None
        return float(text)
    except (TypeError, ValueError):
        return None


def _parse_optional_bool(raw):
    if raw is None:
        return None
    value = str(raw).strip().lower()
    if not value:
        return None
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    return None


def _extract_client_audio_diagnostics(form):
    if form is None:
        return None
    diagnostics = {
        "format": form.get("client_audio_format"),
        "recorder_type": form.get("client_audio_recorder_type"),
        "duration_ms": _parse_optional_float(form.get("client_audio_duration_ms")),
        "sample_rate": _parse_optional_float(form.get("client_audio_sample_rate")),
        "channels": _parse_optional_float(form.get("client_audio_channels")),
        "peak": _parse_optional_float(form.get("client_audio_peak")),
        "rms": _parse_optional_float(form.get("client_audio_rms")),
        "mean_db": _parse_optional_float(form.get("client_audio_mean_db")),
        "max_db": _parse_optional_float(form.get("client_audio_max_db")),
        "speech_ratio": _parse_optional_float(form.get("client_audio_speech_ratio")),
        "trimmed_ms": _parse_optional_float(form.get("client_audio_trimmed_ms")),
        "trimmed": _parse_optional_bool(form.get("client_audio_trimmed")),
        "clipped": _parse_optional_bool(form.get("client_audio_clipped")),
        "gain_applied": _parse_optional_float(form.get("client_audio_gain_applied")),
        "gain_db": _parse_optional_float(form.get("client_audio_gain_db")),
        "send_mode": form.get("client_voice_send_mode"),
    }
    if not any(value is not None and value != "" for value in diagnostics.values()):
        return None
    return diagnostics


def _audio_duration_from_meta(meta, fallback=None):
    if not isinstance(meta, dict):
        return fallback
    value = meta.get("prepared_duration_seconds")
    if isinstance(value, (int, float)):
        return float(value)
    value = meta.get("original_duration_seconds")
    if isinstance(value, (int, float)):
        return float(value)
    return fallback


def _client_audio_suggests_real_speech(client_audio_diagnostics):
    if not isinstance(client_audio_diagnostics, dict):
        return False
    speech_ratio = client_audio_diagnostics.get("speech_ratio")
    mean_db = client_audio_diagnostics.get("mean_db")
    peak = client_audio_diagnostics.get("peak")
    duration_ms = client_audio_diagnostics.get("duration_ms")
    if isinstance(speech_ratio, (int, float)) and speech_ratio >= 0.08:
        return True
    if isinstance(mean_db, (int, float)) and mean_db >= -36:
        return True
    if isinstance(peak, (int, float)) and peak >= 0.035:
        return True
    if isinstance(duration_ms, (int, float)) and duration_ms >= 1200 and isinstance(mean_db, (int, float)) and mean_db >= -42:
        return True
    return False


def _should_retry_with_safe_audio(original_duration, prepared_meta, client_audio_diagnostics, min_audio_seconds):
    prepared_duration = _audio_duration_from_meta(prepared_meta, fallback=original_duration)
    trimmed_seconds = prepared_meta.get("trimmed_seconds") if isinstance(prepared_meta, dict) else None
    if (
        isinstance(original_duration, (int, float))
        and isinstance(prepared_duration, (int, float))
        and original_duration >= max(min_audio_seconds, 0.45)
        and prepared_duration < min_audio_seconds
    ):
        return True
    if (
        isinstance(trimmed_seconds, (int, float))
        and isinstance(original_duration, (int, float))
        and trimmed_seconds >= max(0.5, original_duration * 0.35)
    ):
        return True
    return _client_audio_suggests_real_speech(client_audio_diagnostics) and bool(prepared_meta and prepared_meta.get("trimmed"))


def _is_failed_asr_text(text):
    return isinstance(text, str) and text.strip().startswith("[无法识别语音]")


def _friendly_asr_message(text: str):
    if not isinstance(text, str):
        return '语音识别失败，请改用文字输入或稍后重试'
    raw = text.strip()
    if raw.startswith('[无法识别语音]'):
        raw = raw[len('[无法识别语音]') :].strip()
    lower = raw.lower()
    if 'ffmpeg' in lower:
        return '语音识别不可用：缺少音频处理组件 ffmpeg，请安装后重试'
    if 'whisper' in lower or '未安装' in raw or '组件' in raw:
        return '语音识别不可用：语音识别组件未就绪，请安装依赖后重试'
    if raw:
        return f'语音识别失败：{raw}'
    return '语音识别失败，请改用文字输入或稍后重试'


def _success(payload=None, status_code: int = 200, **extra):
    body = {'success': True, 'data': payload}
    if isinstance(payload, dict):
        body.update(payload)
    if extra:
        body.update(extra)
    resp = jsonify(body)
    resp.status_code = status_code
    return resp


def _error(code: str, message: str, status_code: int = 400, details=None):
    body = {
        'success': False,
        'message': message,
        'error': {
            'code': code,
            'message': message,
        },
    }
    if details is not None:
        body['error']['details'] = details
    resp = jsonify(body)
    resp.status_code = status_code
    return resp


def _log(level: int, msg: str, **fields):
    extra = {
        'request_id': getattr(g, 'request_id', None),
        'path': request.path if request else None,
        'method': request.method if request else None,
    }
    user_id = getattr(g, "user_id", None)
    if user_id:
        extra['user_id'] = user_id
    extra.update(fields)
    logger.log(level, msg, extra=extra)


def _sse_json(payload: dict):
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _resolve_chat_mode(raw) -> str:
    value = str(raw or "").strip().lower()
    return "offline" if value == "offline" else "online"


def _resolve_user_input_type(raw) -> str:
    value = str(raw or "").strip().lower()
    return "voice" if value == "voice" else "text"


def _normalize_audio_filename(raw, require_exists=False):
    if raw is None:
        return None
    value = str(raw).strip()
    if not value:
        return None
    normalized = value.replace('\\', '/')
    filename = os.path.basename(normalized)
    if not filename or filename in {'.', '..'}:
        return None
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", filename):
        return None
    audio_path = os.path.abspath(os.path.join(audios_dir, filename))
    audio_root = os.path.abspath(audios_dir)
    if not (audio_path == audio_root or audio_path.startswith(audio_root + os.sep)):
        return None
    if require_exists and not os.path.exists(audio_path):
        return None
    return filename


def _audio_url(filename):
    safe_name = _normalize_audio_filename(filename)
    return f"/api/audio/{safe_name}" if safe_name else None


def _with_audio_urls(row):
    if not isinstance(row, dict):
        return row
    item = dict(row)
    audio_path = item.get('audio_path')
    user_audio_path = item.get('user_audio_path')
    if audio_path:
        item['audio_url'] = _audio_url(audio_path)
    if user_audio_path:
        item['user_audio_url'] = _audio_url(user_audio_path)
    return item


def _generate_assistant_reply(user_id: str, user_input: str, chat_mode: str) -> str:
    if chat_mode == "offline":
        return generate_offline_knowledge_reply(user_id, user_input)
    return generate_response(user_id, user_input)


class AuthError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 401):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def _user_to_payload(user: dict):
    if not user:
        return None
    return {
        "id": user.get("id"),
        "nickname": user.get("nickname"),
        "avatar_url": user.get("avatar_url"),
        "email": user.get("email"),
        "phone": user.get("phone"),
        "created_at": user.get("created_at"),
        "updated_at": user.get("updated_at"),
        "last_login_at": user.get("last_login_at"),
        "disabled": bool(user.get("disabled")) if "disabled" in user else False,
    }


def _create_tokens(user_id: str):
    now = datetime.now(timezone.utc)
    csrf_token = uuid.uuid4().hex
    payload = {
        'sub': user_id,
        'iat': int(now.timestamp()),
        'exp': int((now + timedelta(minutes=JWT_EXPIRES_MINUTES)).timestamp()),
        'csrf': csrf_token,
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token, csrf_token


def _decode_token(token: str):
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise AuthError('TOKEN_EXPIRED', '登录已过期，请重新登录', 401)
    except jwt.InvalidTokenError:
        raise AuthError('INVALID_TOKEN', '无效的认证令牌', 401)


def auth_required(require_csrf: bool = True):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get('Authorization') or ''
            if not auth_header.startswith('Bearer '):
                raise AuthError('MISSING_TOKEN', '缺少认证信息', 401)
            token = auth_header.split(' ', 1)[1].strip()
            if not token:
                raise AuthError('MISSING_TOKEN', '缺少认证信息', 401)
            payload = _decode_token(token)
            user_id = _normalize_user_id(payload.get('sub'))
            if not user_id:
                raise AuthError('INVALID_USER', '令牌中的用户信息无效', 401)
            g.user_id = user_id
            g.auth_payload = payload
            if request.method in ('POST', 'PUT', 'PATCH', 'DELETE') and require_csrf:
                header_token = request.headers.get('X-CSRF-Token') or request.headers.get('X-Csrf-Token')
                if not header_token or header_token != payload.get('csrf'):
                    raise AuthError('CSRF_INVALID', '安全校验失败，请刷新页面后重试', 403)
            return func(*args, **kwargs)

        return wrapper

    return decorator


@app.before_request
def _attach_request_context():
    g.request_id = uuid.uuid4().hex


@app.after_request
def _attach_response_headers(response):
    request_id = getattr(g, 'request_id', None)
    if request_id:
        response.headers['X-Request-Id'] = request_id
    return response


@app.errorhandler(AuthError)
def _handle_auth_error(err: AuthError):
    return _error(err.code, err.message, err.status_code)


def _require_admin():
    user_id = getattr(g, "user_id", None)
    if user_id != ADMIN_USER_ID:
        raise AuthError("FORBIDDEN", "无权限访问该资源", 403)


@app.route("/api/auth/register", methods=["POST"])
def register():
    try:
        data = request.get_json()
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        raw_user_id = data.get("user_id")
        password = data.get("password")
        nickname = data.get("nickname")
        email = _normalize_email(data.get("email"))
        phone = data.get("phone")
        avatar_url = data.get("avatar_url")
        user_id = _normalize_user_id(raw_user_id)
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不合法", 400)
        if not isinstance(password, str) or len(password) < 6:
            return _error("INVALID_PARAMS", "密码长度至少为6位", 400)
        if get_user_by_id(user_id) is not None:
            return _error("USER_EXISTS", "用户已存在，请直接登录", 409)
        if email and get_user_by_email(email) is not None:
            return _error("EMAIL_EXISTS", "邮箱已被注册，请直接登录或更换邮箱", 409)
        password_hash = generate_password_hash(password)
        create_user(
            user_id=user_id,
            password_hash=password_hash,
            nickname=nickname,
            email=email,
            phone=phone,
            avatar_url=avatar_url,
            disabled=False,
        )
        user = get_user_by_id(user_id)
        token, csrf_token = _create_tokens(user_id)
        g.user_id = user_id
        _log(logging.INFO, "user_registered")
        payload = {
            "user": _user_to_payload(user),
            "token": token,
            "csrf_token": csrf_token,
        }
        return _success(payload, 201, **payload)
    except IntegrityError as e:
        _log(logging.WARNING, "register_conflict", error_code="REGISTER_CONFLICT", details=str(e))
        return _error("REGISTER_CONFLICT", "用户ID或邮箱已存在", 409)
    except Exception as e:
        _log(logging.ERROR, "register_failed", error_code="REGISTER_FAILED", details=str(e))
        return _error("REGISTER_FAILED", "注册失败，请稍后重试", 500)


@app.route("/api/auth/login", methods=["POST"])
def login():
    try:
        data = request.get_json()
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        raw_user_id = data.get("user_id") or data.get("identifier")
        password = data.get("password")
        if not isinstance(raw_user_id, str) or not isinstance(password, str) or not password:
            return _error("INVALID_PARAMS", "用户ID和密码不能为空", 400)
        user_id = _normalize_user_id(raw_user_id)
        user = None
        if user_id:
            user = get_user_by_id(user_id)
        if user is None and "@" in raw_user_id:
            user = get_user_by_email(raw_user_id)
            if user:
                user_id = user.get("id")
        if not user:
            return _error("INVALID_CREDENTIALS", "用户名或密码错误", 401)
        if user.get("disabled"):
            return _error("USER_DISABLED", "账号已被禁用，请联系管理员", 403)
        if not user.get("password_hash") or not check_password_hash(user["password_hash"], password):
            return _error("INVALID_CREDENTIALS", "用户名或密码错误", 401)
        update_user_login_time(user_id)
        user = get_user_by_id(user_id)
        token, csrf_token = _create_tokens(user_id)
        g.user_id = user_id
        _log(logging.INFO, "user_login_success")
        stats = get_user_statistics(user_id)
        recent_history = get_user_recent_history(user_id, limit=20)
        payload = {
            "user": _user_to_payload(user),
            "token": token,
            "csrf_token": csrf_token,
            "statistics": stats,
            "recent_history": recent_history,
        }
        return _success(payload, 200, **payload)
    except Exception as e:
        _log(logging.ERROR, "login_failed", error_code="LOGIN_FAILED", details=str(e))
        return _error("LOGIN_FAILED", "登录失败，请稍后重试", 500)


@app.route("/api/auth/refresh", methods=["POST"])
@auth_required(require_csrf=False)
def refresh_token():
    try:
        user_id = g.user_id
        user = get_user_by_id(user_id)
        if not user:
            return _error("USER_NOT_FOUND", "用户不存在", 404)
        if user.get("disabled"):
            return _error("USER_DISABLED", "账号已被禁用，请联系管理员", 403)
        token, csrf_token = _create_tokens(user_id)
        stats = get_user_statistics(user_id)
        recent_history = get_user_recent_history(user_id, limit=20)
        payload = {
            "user": _user_to_payload(user),
            "token": token,
            "csrf_token": csrf_token,
            "statistics": stats,
            "recent_history": recent_history,
        }
        return _success(payload, 200, **payload)
    except Exception as e:
        _log(logging.ERROR, "refresh_token_failed", error_code="REFRESH_FAILED", details=str(e))
        return _error("REFRESH_FAILED", "刷新登录状态失败，请稍后重试", 500)


@app.route("/api/admin/users", methods=["GET"])
@auth_required(require_csrf=False)
def admin_list_users():
    try:
        _require_admin()
        limit = request.args.get("limit", default=50, type=int)
        offset = request.args.get("offset", default=0, type=int)
        if limit <= 0:
            limit = 50
        if limit > 200:
            limit = 200
        if offset < 0:
            offset = 0
        users = list_users(limit=limit, offset=offset)
        payload_users = [_user_to_payload(u) for u in users]
        payload = {
            "items": payload_users,
            "limit": limit,
            "offset": offset,
        }
        return _success(payload, 200, **payload)
    except AuthError:
        raise
    except Exception as e:
        _log(logging.ERROR, "admin_list_users_failed", error_code="ADMIN_LIST_USERS_FAILED", details=str(e))
        return _error("ADMIN_LIST_USERS_FAILED", "获取用户列表失败，请稍后重试", 500)


@app.route("/api/admin/users", methods=["POST"])
@auth_required()
def admin_create_user():
    try:
        _require_admin()
        data = request.get_json()
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        raw_user_id = data.get("user_id")
        password = data.get("password")
        nickname = data.get("nickname")
        email = _normalize_email(data.get("email"))
        phone = data.get("phone")
        avatar_url = data.get("avatar_url")
        disabled_flag = bool(data.get("disabled")) if "disabled" in data else False
        user_id = _normalize_user_id(raw_user_id)
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不合法", 400)
        if not isinstance(password, str) or len(password) < 6:
            return _error("INVALID_PARAMS", "密码长度至少为6位", 400)
        if get_user_by_id(user_id) is not None:
            return _error("USER_EXISTS", "用户已存在", 409)
        if email and get_user_by_email(email) is not None:
            return _error("EMAIL_EXISTS", "邮箱已被注册", 409)
        password_hash = generate_password_hash(password)
        create_user(
            user_id=user_id,
            password_hash=password_hash,
            nickname=nickname,
            email=email,
            phone=phone,
            avatar_url=avatar_url,
            disabled=disabled_flag,
        )
        user = get_user_by_id(user_id)
        payload = {"user": _user_to_payload(user)}
        return _success(payload, 201, **payload)
    except AuthError:
        raise
    except IntegrityError as e:
        _log(logging.WARNING, "admin_create_user_conflict", error_code="ADMIN_CREATE_USER_CONFLICT", details=str(e))
        return _error("ADMIN_CREATE_USER_CONFLICT", "用户ID或邮箱已存在", 409)
    except Exception as e:
        _log(logging.ERROR, "admin_create_user_failed", error_code="ADMIN_CREATE_USER_FAILED", details=str(e))
        return _error("ADMIN_CREATE_USER_FAILED", "创建用户失败，请稍后重试", 500)


@app.route("/api/admin/users/<user_id>", methods=["GET"])
@auth_required(require_csrf=False)
def admin_get_user(user_id):
    try:
        _require_admin()
        normalized_id = _normalize_user_id(user_id)
        if not normalized_id:
            return _error("INVALID_PARAMS", "用户ID不合法", 400)
        user = get_user_by_id(normalized_id)
        if not user:
            return _error("USER_NOT_FOUND", "用户不存在", 404)
        payload = {"user": _user_to_payload(user)}
        return _success(payload, 200, **payload)
    except AuthError:
        raise
    except Exception as e:
        _log(logging.ERROR, "admin_get_user_failed", error_code="ADMIN_GET_USER_FAILED", details=str(e))
        return _error("ADMIN_GET_USER_FAILED", "获取用户信息失败，请稍后重试", 500)


@app.route("/api/admin/users/<user_id>", methods=["PUT"])
@auth_required()
def admin_update_user(user_id):
    try:
        _require_admin()
        data = request.get_json()
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        normalized_id = _normalize_user_id(user_id)
        if not normalized_id:
            return _error("INVALID_PARAMS", "用户ID不合法", 400)
        nickname = data.get("nickname")
        email = data.get("email")
        phone = data.get("phone")
        avatar_url = data.get("avatar_url")
        base_updated_at = data.get("base_updated_at")
        new_password = data.get("new_password")
        next_profile, conflict_profile = update_user_profile(
            user_id=normalized_id,
            nickname=nickname,
            email=email,
            phone=phone,
            avatar_url=avatar_url,
            base_updated_at=base_updated_at,
        )
        if conflict_profile is not None:
            _log(logging.WARNING, "update_profile_conflict", error_code="PROFILE_CONFLICT", details=app.json.dumps(conflict_profile))
            return _error("PROFILE_CONFLICT", "资料已在其他设备修改，请刷新后重试", 409)
        if next_profile is None:
            return _error("USER_NOT_FOUND", "用户不存在", 404)
        if isinstance(new_password, str) and new_password:
            if len(new_password) < 6:
                return _error("INVALID_PARAMS", "密码长度至少为6位", 400)
            password_hash = generate_password_hash(new_password)
            update_user_password(normalized_id, password_hash)
        user = get_user_by_id(normalized_id)
        payload = {"user": _user_to_payload(user)}
        return _success(payload, 200, **payload)
    except AuthError:
        raise
    except Exception as e:
        _log(logging.ERROR, "admin_update_user_failed", error_code="ADMIN_UPDATE_USER_FAILED", details=str(e))
        return _error("ADMIN_UPDATE_USER_FAILED", "更新用户信息失败，请稍后重试", 500)


@app.route("/api/admin/users/<user_id>/status", methods=["POST"])
@auth_required()
def admin_set_user_status(user_id):
    try:
        _require_admin()
        data = request.get_json()
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        if "disabled" not in data:
            return _error("INVALID_PARAMS", "缺少状态参数", 400)
        disabled_flag = bool(data.get("disabled"))
        normalized_id = _normalize_user_id(user_id)
        if not normalized_id:
            return _error("INVALID_PARAMS", "用户ID不合法", 400)
        if normalized_id == ADMIN_USER_ID and disabled_flag:
            return _error("FORBIDDEN", "不能禁用管理员账号", 403)
        user = get_user_by_id(normalized_id)
        if not user:
            return _error("USER_NOT_FOUND", "用户不存在", 404)
        set_user_disabled(normalized_id, disabled_flag)
        updated = get_user_by_id(normalized_id)
        payload = {"user": _user_to_payload(updated)}
        return _success(payload, 200, **payload)
    except AuthError:
        raise
    except Exception as e:
        _log(logging.ERROR, "admin_set_user_status_failed", error_code="ADMIN_SET_USER_STATUS_FAILED", details=str(e))
        return _error("ADMIN_SET_USER_STATUS_FAILED", "更新用户状态失败，请稍后重试", 500)


@app.route("/api/admin/users/<user_id>", methods=["DELETE"])
@auth_required()
def admin_delete_user(user_id):
    try:
        _require_admin()
        normalized_id = _normalize_user_id(user_id)
        if not normalized_id:
            return _error("INVALID_PARAMS", "用户ID不合法", 400)
        
        # 不允许删除管理员账号
        if normalized_id == ADMIN_USER_ID:
            return _error("FORBIDDEN", "不能删除管理员账号", 403)
            
        user = get_user_by_id(normalized_id)
        if not user:
            return _error("USER_NOT_FOUND", "用户不存在", 404)
            
        success = delete_user(normalized_id)
        if success:
            _log(logging.INFO, "admin_user_deleted", user_id=normalized_id)
            return _success({"message": "用户已删除"}, 200, message="用户已删除")
        else:
            return _error("DELETE_FAILED", "删除用户失败", 500)
    except AuthError:
        raise
    except Exception as e:
        _log(logging.ERROR, "admin_delete_user_failed", error_code="ADMIN_DELETE_USER_FAILED", details=str(e))
        return _error("ADMIN_DELETE_USER_FAILED", "删除用户失败，请稍后重试", 500)


@app.route("/api/user/profile", methods=["GET"])
@auth_required(require_csrf=False)
def get_profile():
    try:
        user_id = g.user_id
        user = get_user_by_id(user_id)
        if not user:
            return _error("USER_NOT_FOUND", "用户不存在", 404)
        stats = get_user_statistics(user_id)
        recent_history = get_user_recent_history(user_id, limit=20)
        payload = {
            "user": _user_to_payload(user),
            "statistics": stats,
            "recent_history": recent_history,
        }
        return _success(payload, 200, **payload)
    except Exception as e:
        _log(logging.ERROR, "get_profile_failed", error_code="PROFILE_GET_FAILED", details=str(e))
        return _error("PROFILE_GET_FAILED", "获取个人资料失败，请稍后重试", 500)


@app.route("/api/user/profile", methods=["PUT"])
@auth_required()
def update_profile():
    try:
        data = request.get_json()
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        user_id = g.user_id
        nickname = data.get("nickname")
        email = data.get("email")
        phone = data.get("phone")
        avatar_url = data.get("avatar_url")
        base_updated_at = data.get("base_updated_at")
        next_profile, conflict_profile = update_user_profile(
            user_id=user_id,
            nickname=nickname,
            email=email,
            phone=phone,
            avatar_url=avatar_url,
            base_updated_at=base_updated_at,
        )
        if conflict_profile is not None:
            _log(logging.WARNING, "update_profile_conflict", error_code="PROFILE_CONFLICT", details=app.json.dumps(conflict_profile))
            return _error("PROFILE_CONFLICT", "资料已在其他设备修改，请刷新后重试", 409)
        if next_profile is None:
            return _error("USER_NOT_FOUND", "用户不存在", 404)
        user = get_user_by_id(user_id)
        payload = {"user": _user_to_payload(user)}
        return _success(payload, 200, **payload)
    except Exception as e:
        _log(logging.ERROR, "update_profile_failed", error_code="PROFILE_UPDATE_FAILED", details=str(e))
        return _error("PROFILE_UPDATE_FAILED", "更新个人资料失败，请稍后重试", 500)


def _theme_rgb_to_hex(theme_rgb):
    try:
        r = int(theme_rgb.get("r"))
        g = int(theme_rgb.get("g"))
        b = int(theme_rgb.get("b"))
    except Exception:
        return None
    r = max(0, min(255, r))
    g = max(0, min(255, g))
    b = max(0, min(255, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def _normalize_theme_rgb(value):
    if not isinstance(value, dict):
        return None
    try:
        r = int(value.get("r"))
        g = int(value.get("g"))
        b = int(value.get("b"))
    except Exception:
        return None
    r = max(0, min(255, r))
    g = max(0, min(255, g))
    b = max(0, min(255, b))
    return {"r": r, "g": g, "b": b}


@app.route("/api/user/theme", methods=["GET"])
@auth_required(require_csrf=False)
def get_user_theme_api():
    try:
        user_id = g.user_id
        settings = get_user_theme(user_id)
        if not settings:
            default_rgb = {"r": 0, "g": 255, "b": 255}
            payload = {"theme_rgb": default_rgb, "theme_color": _theme_rgb_to_hex(default_rgb)}
            return _success(payload, 200, **payload)
        theme_rgb = settings.get("theme_rgb") or {"r": 0, "g": 255, "b": 255}
        payload = {**settings, "theme_color": _theme_rgb_to_hex(theme_rgb)}
        return _success(payload, 200, **payload)
    except Exception as e:
        _log(logging.ERROR, "get_user_theme_failed", error_code="THEME_GET_FAILED", details=str(e))
        return _error("THEME_GET_FAILED", "获取主题设置失败，请稍后重试", 500)


@app.route("/api/user/theme", methods=["PUT"])
@auth_required()
def update_user_theme_api():
    try:
        data = request.get_json()
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        theme_rgb = _normalize_theme_rgb(data.get("theme_rgb"))
        if not theme_rgb:
            return _error("INVALID_PARAMS", "主题参数不能为空", 400)
        user_id = g.user_id
        next_settings, _before = upsert_user_theme(user_id, theme_rgb)
        payload = {**(next_settings or {}), "theme_color": _theme_rgb_to_hex(theme_rgb)}
        return _success(payload, 200, **payload)
    except Exception as e:
        _log(logging.ERROR, "update_user_theme_failed", error_code="THEME_UPDATE_FAILED", details=str(e))
        return _error("THEME_UPDATE_FAILED", "更新主题设置失败，请稍后重试", 500)


@app.route("/api/user/theme", methods=["DELETE"])
@auth_required()
def reset_user_theme_api():
    try:
        user_id = g.user_id
        deleted, before = delete_user_theme(user_id)
        default_rgb = {"r": 0, "g": 255, "b": 255}
        payload = {"deleted": int(deleted), "theme_rgb": default_rgb, "theme_color": _theme_rgb_to_hex(default_rgb)}
        _log(logging.INFO, "user_theme_reset", details=json.dumps({"deleted": deleted}, ensure_ascii=False))
        return _success(payload, 200, **payload)
    except Exception as e:
        _log(logging.ERROR, "reset_user_theme_failed", error_code="THEME_RESET_FAILED", details=str(e))
        return _error("THEME_RESET_FAILED", "重置主题设置失败，请稍后重试", 500)


@app.route("/api/user/password", methods=["POST"])
@auth_required()
def change_password():
    try:
        data = request.get_json()
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        user_id = g.user_id
        old_password = data.get("old_password")
        new_password = data.get("new_password")
        if not isinstance(old_password, str) or not isinstance(new_password, str):
            return _error("INVALID_PARAMS", "密码不能为空", 400)
        if len(new_password) < 6:
            return _error("INVALID_PARAMS", "新密码长度至少为6位", 400)
        user = get_user_by_id(user_id)
        if not user or not user.get("password_hash"):
            return _error("INVALID_CREDENTIALS", "原密码错误", 401)
        if not check_password_hash(user["password_hash"], old_password):
            return _error("INVALID_CREDENTIALS", "原密码错误", 401)
        password_hash = generate_password_hash(new_password)
        update_user_password(user_id, password_hash)
        _log(logging.INFO, "user_password_changed")
        return _success({"message": "密码已更新"}, 200, message="密码已更新")
    except Exception as e:
        _log(logging.ERROR, "change_password_failed", error_code="PASSWORD_CHANGE_FAILED", details=str(e))
        return _error("PASSWORD_CHANGE_FAILED", "修改密码失败，请稍后重试", 500)


@app.route("/api/user/backup", methods=["GET"])
@auth_required(require_csrf=False)
def export_backup():
    try:
        user_id = g.user_id
        payload = get_user_backup_payload(user_id)
        if not payload:
            return _error("USER_NOT_FOUND", "用户不存在或没有可导出的数据", 404)
        return _success({"backup": payload}, 200, backup=payload)
    except Exception as e:
        _log(logging.ERROR, "export_backup_failed", error_code="BACKUP_EXPORT_FAILED", details=str(e))
        return _error("BACKUP_EXPORT_FAILED", "导出数据失败，请稍后重试", 500)


@app.route("/api/avatar/<path:filename>", methods=["GET"])
def serve_avatar(filename: str):
    if not filename:
        return _error("INVALID_PARAMS", "文件名不能为空", 400)
    if os.path.sep in filename or ".." in filename:
        return _error("INVALID_PARAMS", "文件名不合法", 400)
    user_path = os.path.join(user_avatars_dir, filename)
    bot_path = os.path.join(bot_avatars_dir, filename)
    legacy_path = os.path.join(avatars_dir, filename)
    if os.path.isfile(user_path):
        resp = send_from_directory(user_avatars_dir, filename)
    elif os.path.isfile(bot_path):
        resp = send_from_directory(bot_avatars_dir, filename)
    elif os.path.isfile(legacy_path):
        resp = send_from_directory(avatars_dir, filename)
    else:
        return _error("NOT_FOUND", "文件不存在", 404)
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


@app.route("/assets/avatars/users/default.svg", methods=["GET"])
def serve_default_user_avatar():
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<defs>
  <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#22d3ee" stop-opacity="0.65"/>
    <stop offset="1" stop-color="#3b82f6" stop-opacity="0.65"/>
  </linearGradient>
</defs>
<rect width="128" height="128" rx="64" fill="url(#g)"/>
<circle cx="64" cy="54" r="22" fill="rgba(255,255,255,0.9)"/>
<path d="M22 112c6-23 24-36 42-36s36 13 42 36" fill="rgba(255,255,255,0.9)"/>
</svg>"""
    resp = Response(svg, mimetype="image/svg+xml; charset=utf-8")
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


@app.route("/assets/avatars/bots/default.svg", methods=["GET"])
def serve_default_bot_avatar():
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<defs>
  <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#94a3b8" stop-opacity="0.65"/>
    <stop offset="1" stop-color="#334155" stop-opacity="0.65"/>
  </linearGradient>
</defs>
<rect width="128" height="128" rx="24" fill="url(#g)"/>
<rect x="26" y="40" width="76" height="56" rx="18" fill="rgba(255,255,255,0.9)"/>
<circle cx="50" cy="68" r="8" fill="#0f172a"/>
<circle cx="78" cy="68" r="8" fill="#0f172a"/>
<path d="M44 86c6 6 14 9 20 9s14-3 20-9" stroke="#0f172a" stroke-width="6" stroke-linecap="round" fill="none"/>
<path d="M44 36c2-10 8-16 20-16s18 6 20 16" stroke="rgba(255,255,255,0.9)" stroke-width="6" stroke-linecap="round" fill="none"/>
</svg>"""
    resp = Response(svg, mimetype="image/svg+xml; charset=utf-8")
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


@app.route("/assets/avatars/users/<path:filename>", methods=["GET"])
def serve_user_avatar_asset(filename: str):
    if not filename:
        return _error("INVALID_PARAMS", "文件名不能为空", 400)
    if os.path.sep in filename or ".." in filename:
        return _error("INVALID_PARAMS", "文件名不合法", 400)
    path = os.path.join(user_avatars_dir, filename)
    if os.path.isfile(path):
        resp = send_from_directory(user_avatars_dir, filename)
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return resp
    legacy_path = os.path.join(avatars_dir, filename)
    if os.path.isfile(legacy_path):
        resp = send_from_directory(avatars_dir, filename)
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return resp
    return _error("NOT_FOUND", "文件不存在", 404)


@app.route("/assets/avatars/bots/<path:filename>", methods=["GET"])
def serve_bot_avatar_asset(filename: str):
    if not filename:
        return _error("INVALID_PARAMS", "文件名不能为空", 400)
    if os.path.sep in filename or ".." in filename:
        return _error("INVALID_PARAMS", "文件名不合法", 400)
    path = os.path.join(bot_avatars_dir, filename)
    if os.path.isfile(path):
        resp = send_from_directory(bot_avatars_dir, filename)
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return resp
    legacy_path = os.path.join(avatars_dir, filename)
    if os.path.isfile(legacy_path):
        resp = send_from_directory(avatars_dir, filename)
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return resp
    return _error("NOT_FOUND", "文件不存在", 404)


@app.route("/api/bot/avatar/meta", methods=["GET"])
def get_bot_avatar_meta():
    profile = get_bot_profile() or {}
    avatar_url = profile.get("avatar_url") or "/assets/avatars/bots/default.svg"
    updated_at = profile.get("updated_at") or "default"
    payload = {"avatar_url": avatar_url, "updated_at": updated_at}
    return _success(payload, 200, **payload)


@app.route("/api/bot/profile", methods=["GET"])
def get_public_bot_profile():
    profile = get_bot_profile() or {}
    payload = {
        "bot": {
            "name": profile.get("name") or "智能语音助手",
            "avatar_url": profile.get("avatar_url") or "/assets/avatars/bots/default.svg",
            "updated_at": profile.get("updated_at") or "default",
        }
    }
    return _success(payload, 200, **payload)


@app.route("/api/admin/bot/profile", methods=["GET"])
@auth_required()
def get_admin_bot_profile():
    if g.user_id != ADMIN_USER_ID:
        return _error("FORBIDDEN", "无权限操作", 403)
    profile = get_bot_profile() or {}
    payload = {
        "bot": {
            "name": profile.get("name") or "智能语音助手",
            "avatar_url": profile.get("avatar_url") or "/assets/avatars/bots/default.svg",
            "updated_at": profile.get("updated_at"),
        }
    }
    return _success(payload, 200, **payload)


@app.route("/api/admin/bot/profile", methods=["PUT"])
@auth_required()
def update_admin_bot_profile():
    try:
        if g.user_id != ADMIN_USER_ID:
            return _error("FORBIDDEN", "无权限操作", 403)
        name = None
        base_updated_at = None
        if request.is_json:
            data = request.get_json(silent=True) or {}
            name = data.get("name")
            base_updated_at = data.get("base_updated_at")
        else:
            name = request.form.get("name")
            base_updated_at = request.form.get("base_updated_at")

        if isinstance(name, str):
            name = name.strip()
            if not name:
                return _error("INVALID_PARAMS", "机器人名称不能为空", 400)
            if len(name) > 32:
                return _error("INVALID_PARAMS", "机器人名称过长（最多32个字符）", 400)
        else:
            name = None

        file = request.files.get("file") if request.files else None
        avatar_url = None
        if file and file.filename:
            max_bytes = int(os.getenv("BOT_AVATAR_MAX_BYTES", str(2 * 1024 * 1024)))
            file.stream.seek(0, os.SEEK_END)
            size = file.stream.tell()
            file.stream.seek(0)
            if size > max_bytes:
                return _error("FILE_TOO_LARGE", "头像文件过大，请选择较小的图片", 400)
            allowed_mime = {"image/png", "image/jpeg", "image/jpg"}
            if file.mimetype not in allowed_mime:
                return _error("INVALID_FILE_TYPE", "仅支持 PNG/JPG 图片", 400)
            ext = os.path.splitext(file.filename)[1].lower()
            if ext not in {".png", ".jpg", ".jpeg"}:
                if file.mimetype == "image/png":
                    ext = ".png"
                elif file.mimetype in {"image/jpeg", "image/jpg"}:
                    ext = ".jpg"
                else:
                    ext = ".jpg"
            ts = datetime.utcnow().strftime("%Y%m%d%H%M%S")
            filename = f"bot_{ts}_{uuid.uuid4().hex[:8]}{ext}"
            path = os.path.join(bot_avatars_dir, filename)
            file.save(path)
            avatar_url = f"/assets/avatars/bots/{filename}"

        if name is None and avatar_url is None:
            return _error("INVALID_PARAMS", "未提供任何可更新字段", 400)

        next_profile, conflict = update_bot_profile(
            actor_id=g.user_id,
            name=name,
            avatar_url=avatar_url,
            base_updated_at=base_updated_at,
        )
        if conflict is not None:
            _log(logging.WARNING, "update_bot_profile_conflict", error_code="BOT_PROFILE_CONFLICT", details=app.json.dumps(conflict))
            return _error("BOT_PROFILE_CONFLICT", "资料已在其他设备修改，请刷新后重试", 409)
        if next_profile is None:
            return _error("BOT_PROFILE_NOT_FOUND", "机器人资料不存在", 404)

        payload = {"bot": next_profile}
        _log(logging.INFO, "bot_profile_updated")
        return _success(payload, 200, **payload)
    except Exception as e:
        _log(logging.ERROR, "update_bot_profile_failed", error_code="BOT_PROFILE_UPDATE_FAILED", details=str(e))
        return _error("BOT_PROFILE_UPDATE_FAILED", "更新机器人资料失败，请稍后重试", 500)


@app.route("/api/admin/bot/change-logs", methods=["GET"])
@auth_required()
def list_admin_bot_change_logs():
    try:
        if g.user_id != ADMIN_USER_ID:
            return _error("FORBIDDEN", "无权限操作", 403)
        limit_raw = request.args.get("limit")
        offset_raw = request.args.get("offset")
        try:
            limit = int(limit_raw) if limit_raw is not None else 20
        except Exception:
            limit = 20
        try:
            offset = int(offset_raw) if offset_raw is not None else 0
        except Exception:
            offset = 0
        limit = max(1, min(100, limit))
        offset = max(0, offset)
        logs = list_change_logs("bot_profile", "1", limit=limit, offset=offset)
        payload = {"logs": logs, "limit": limit, "offset": offset}
        return _success(payload, 200, **payload)
    except Exception as e:
        _log(logging.ERROR, "list_bot_change_logs_failed", error_code="BOT_CHANGELOGS_FAILED", details=str(e))
        return _error("BOT_CHANGELOGS_FAILED", "获取变更记录失败，请稍后重试", 500)


@app.route("/api/user/avatar", methods=["POST"])
@auth_required()
def upload_avatar():
    try:
        if "file" not in request.files:
            return _error("INVALID_PARAMS", "文件不能为空", 400)
        file = request.files["file"]
        if not file or not file.filename:
            return _error("INVALID_PARAMS", "文件不能为空", 400)
        max_bytes = int(os.getenv("AVATAR_MAX_BYTES", str(2 * 1024 * 1024)))
        file.stream.seek(0, os.SEEK_END)
        size = file.stream.tell()
        file.stream.seek(0)
        if size > max_bytes:
            return _error("FILE_TOO_LARGE", "头像文件过大，请选择较小的图片", 400)
        allowed_mime = {"image/png", "image/jpeg", "image/jpg"}
        if file.mimetype not in allowed_mime:
            return _error("INVALID_FILE_TYPE", "仅支持 PNG/JPG 图片", 400)
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in {".png", ".jpg", ".jpeg"}:
            if file.mimetype == "image/png":
                ext = ".png"
            elif file.mimetype in {"image/jpeg", "image/jpg"}:
                ext = ".jpg"
            else:
                ext = ".jpg"
        user_id = g.user_id
        ts = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        filename = f"{user_id}_{ts}{ext}"
        path = os.path.join(user_avatars_dir, filename)
        file.save(path)
        avatar_url = f"/assets/avatars/users/{filename}"
        update_user_profile(user_id=user_id, avatar_url=avatar_url)
        user = get_user_by_id(user_id)
        payload = {"user": _user_to_payload(user), "avatar_url": avatar_url}
        return _success(payload, 200, **payload)
    except Exception as e:
        _log(logging.ERROR, "upload_avatar_failed", error_code="AVATAR_UPLOAD_FAILED", details=str(e))
        return _error("AVATAR_UPLOAD_FAILED", "上传头像失败，请稍后重试", 500)


@app.route("/api/user/migrate-history", methods=["POST"])
@auth_required()
def migrate_history():
    try:
        data = request.get_json()
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        source_raw = data.get("source_user_id")
        source_user_id = _normalize_user_id(source_raw)
        target_user_id = g.user_id
        if not source_user_id:
            return _error("INVALID_PARAMS", "来源用户ID不能为空", 400)
        if source_user_id == target_user_id:
            stats = get_user_statistics(target_user_id)
            recent_history = get_user_recent_history(target_user_id, limit=20)
            payload = {
                "migrated": 0,
                "statistics": stats,
                "recent_history": recent_history,
            }
            return _success(payload, 200, **payload)
        if get_user_by_id(source_user_id) is not None:
            return _error("INVALID_SOURCE", "不能从已注册账号迁移记录", 400)
        affected = migrate_chat_history(source_user_id, target_user_id)
        stats = get_user_statistics(target_user_id)
        recent_history = get_user_recent_history(target_user_id, limit=20)
        payload = {
            "migrated": affected,
            "statistics": stats,
            "recent_history": recent_history,
        }
        return _success(payload, 200, **payload)
    except Exception as e:
        _log(logging.ERROR, "migrate_history_failed", error_code="MIGRATE_HISTORY_FAILED", details=str(e))
        return _error("MIGRATE_HISTORY_FAILED", "迁移历史记录失败，请稍后重试", 500)


@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_root_or_frontend(path: str):
    if path.startswith('api'):
        return _error('NOT_FOUND', '页面不存在', 404)
    if os.path.isfile(frontend_index_file):
        file_path = os.path.join(frontend_dist_dir, path) if path else None
        if file_path and os.path.isfile(file_path):
            return send_from_directory(frontend_dist_dir, path)
        return send_from_directory(frontend_dist_dir, "index.html")
    html = """<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>语音助手后端</title>
    <style>
      body{font-family:system-ui,-apple-system,Segoe UI,Roboto,Helvetica,Arial,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;margin:40px;line-height:1.6}
      code{background:#f3f4f6;padding:2px 6px;border-radius:4px}
      a{color:#2563eb;text-decoration:none}
      a:hover{text-decoration:underline}
      .card{border:1px solid #e5e7eb;border-radius:12px;padding:18px;max-width:780px}
      .muted{color:#6b7280}
    </style>
  </head>
  <body>
    <div class="card">
      <h1>后端服务已启动</h1>
      <p class="muted">当前端点是 API 服务，默认不会提供网页（除非已构建前端并放在 <code>frontend/dist</code>）。</p>
      <ul>
        <li>健康检查：<a href="/api/health">/api/health</a></li>
      </ul>
      <p>如果你想访问前端页面：</p>
      <ul>
        <li>开发模式：在 <code>frontend</code> 目录运行 <code>npm run dev</code>，访问固定地址 <code>http://localhost:5100</code>。</li>
        <li>生产静态：在 <code>frontend</code> 目录运行 <code>npm run build</code>，然后重启后端，再访问本页面即可加载前端。</li>
      </ul>
    </div>
  </body>
</html>"""
    return html, 200, {"Content-Type": "text/html; charset=utf-8"}

@app.route('/api/chat/text', methods=['POST'])
def chat_text():
    """文本对话接口"""
    try:
        # 获取请求数据
        data = request.json
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        user_id = _normalize_user_id(data.get('user_id'))
        user_input = data.get('user_input')
        conversation_id = data.get('conversation_id')
        user_input_type = _resolve_user_input_type(data.get('user_input_type'))
        user_audio_path = _normalize_audio_filename(
            data.get('user_audio_path') or data.get('user_audio_file'),
            require_exists=True,
        )

        # 验证参数
        if not user_id or not user_input:
            return _error("INVALID_PARAMS", "用户ID和输入内容不能为空", 400)
        g.user_id = user_id
        normalize_input_enabled = should_normalize_chat_text('input')
        normalize_output_enabled = should_normalize_chat_text('output')
        request_started_at = time.perf_counter()
        normalize_input_started_at = time.perf_counter()
        normalized_user_input = (
            normalize_chinese_text(user_input, purpose='input')
            if normalize_input_enabled else user_input
        )
        normalize_input_ms = round((time.perf_counter() - normalize_input_started_at) * 1000, 1)
        
        # 如果没有提供conversation_id，创建新对话
        if not conversation_id:
            _ensure_runtime_user_exists(user_id)
            conversation = create_conversation(user_id)
            conversation_id = conversation['id']
        chat_mode = _resolve_chat_mode(data.get('chat_mode'))

        generate_started_at = time.perf_counter()
        assistant_reply = _generate_assistant_reply(user_id, normalized_user_input, chat_mode)
        generate_ms = round((time.perf_counter() - generate_started_at) * 1000, 1)
        normalize_output_started_at = time.perf_counter()
        normalized_reply = (
            normalize_chinese_text(assistant_reply, purpose='output')
            if normalize_output_enabled else assistant_reply
        )
        normalize_output_ms = round((time.perf_counter() - normalize_output_started_at) * 1000, 1)
        save_started_at = time.perf_counter()
        save_chat_history(
            user_id,
            normalized_user_input,
            normalized_reply,
            user_input_type=user_input_type,
            assistant_output_type='text',
            conversation_id=conversation_id,
            user_audio_path=user_audio_path if user_input_type == 'voice' else None,
        )
        save_ms = round((time.perf_counter() - save_started_at) * 1000, 1)
        total_ms = round((time.perf_counter() - request_started_at) * 1000, 1)
        _log(
            logging.INFO,
            "chat_text_timing",
            details=json.dumps({
                "normalize_input_enabled": normalize_input_enabled,
                "normalize_output_enabled": normalize_output_enabled,
                "chat_mode": chat_mode,
                "normalize_input_ms": normalize_input_ms,
                "generate_ms": generate_ms,
                "normalize_output_ms": normalize_output_ms,
                "save_ms": save_ms,
                "total_ms": total_ms,
            }, ensure_ascii=False),
        )
        return _success(
            {"assistant_reply": normalized_reply, "conversation_id": conversation_id},
            200,
            assistant_reply=normalized_reply,
            conversation_id=conversation_id,
        )
    except Exception as e:
        _log(logging.ERROR, "chat_text_failed", error_code="TEXT_CHAT_FAILED", details=str(e))
        return _error("TEXT_CHAT_FAILED", "文本对话失败，请稍后重试", 500)

@app.route('/api/chat/text/stream', methods=['POST'])
def chat_text_stream():
    """流式文本对话接口。"""
    try:
        data = request.json
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)

        user_id = _normalize_user_id(data.get('user_id'))
        user_input = data.get('user_input')
        conversation_id = data.get('conversation_id')
        user_input_type = _resolve_user_input_type(data.get('user_input_type'))
        user_audio_path = _normalize_audio_filename(
            data.get('user_audio_path') or data.get('user_audio_file'),
            require_exists=True,
        )
        chat_mode = _resolve_chat_mode(data.get('chat_mode'))
        if not user_id or not user_input:
            return _error("INVALID_PARAMS", "用户ID和输入内容不能为空", 400)

        g.user_id = user_id
        normalize_input_enabled = should_normalize_chat_text('input')
        normalize_output_enabled = should_normalize_chat_text('output')
        request_started_at = time.perf_counter()
        normalize_input_started_at = time.perf_counter()
        normalized_user_input = (
            normalize_chinese_text(user_input, purpose='input')
            if normalize_input_enabled else user_input
        )
        normalize_input_ms = round((time.perf_counter() - normalize_input_started_at) * 1000, 1)

        if not conversation_id:
            _ensure_runtime_user_exists(user_id)
            conversation = create_conversation(user_id)
            conversation_id = conversation['id']

        def generate():
            assistant_reply = ""
            try:
                yield _sse_json({"type": "meta", "conversation_id": conversation_id})

                generate_started_at = time.perf_counter()
                if chat_mode == 'offline':
                    assistant_reply = _generate_assistant_reply(user_id, normalized_user_input, chat_mode)
                else:
                    for event in stream_generate_response(user_id, normalized_user_input):
                        event_type = event.get("type")
                        if event_type == "delta":
                            delta = event.get("delta") or ""
                            if not delta:
                                continue
                            assistant_reply += delta
                            yield _sse_json(
                                {
                                    "type": "delta",
                                    "delta": delta,
                                    "conversation_id": conversation_id,
                                }
                            )
                        elif event_type == "done":
                            assistant_reply = event.get("assistant_reply") or assistant_reply
                generate_ms = round((time.perf_counter() - generate_started_at) * 1000, 1)

                normalize_output_started_at = time.perf_counter()
                normalized_reply = (
                    normalize_chinese_text(assistant_reply, purpose='output')
                    if normalize_output_enabled and assistant_reply else assistant_reply
                )
                normalize_output_ms = round((time.perf_counter() - normalize_output_started_at) * 1000, 1)

                save_started_at = time.perf_counter()
                save_chat_history(
                    user_id,
                    normalized_user_input,
                    normalized_reply,
                    user_input_type=user_input_type,
                    assistant_output_type='text',
                    conversation_id=conversation_id,
                    user_audio_path=user_audio_path if user_input_type == 'voice' else None,
                )
                save_ms = round((time.perf_counter() - save_started_at) * 1000, 1)
                total_ms = round((time.perf_counter() - request_started_at) * 1000, 1)
                _log(
                    logging.INFO,
                    "chat_text_stream_timing",
                    details=json.dumps(
                        {
                            "normalize_input_enabled": normalize_input_enabled,
                            "normalize_output_enabled": normalize_output_enabled,
                            "chat_mode": chat_mode,
                            "normalize_input_ms": normalize_input_ms,
                            "generate_ms": generate_ms,
                            "normalize_output_ms": normalize_output_ms,
                            "save_ms": save_ms,
                            "total_ms": total_ms,
                        },
                        ensure_ascii=False,
                    ),
                )
                yield _sse_json(
                    {
                        "type": "done",
                        "assistant_reply": normalized_reply,
                        "conversation_id": conversation_id,
                    }
                )
            except GeneratorExit:
                return
            except Exception as e:
                _log(logging.ERROR, "chat_text_stream_failed", error_code="TEXT_CHAT_STREAM_FAILED", details=str(e))
                yield _sse_json(
                    {
                        "type": "error",
                        "message": "文本对话失败，请稍后重试",
                        "conversation_id": conversation_id,
                    }
                )

        response = Response(stream_with_context(generate()), mimetype='text/event-stream')
        response.headers['Cache-Control'] = 'no-cache'
        response.headers['Connection'] = 'keep-alive'
        response.headers['X-Accel-Buffering'] = 'no'
        return response
    except Exception as e:
        _log(logging.ERROR, "chat_text_stream_bootstrap_failed", error_code="TEXT_CHAT_STREAM_BOOTSTRAP_FAILED", details=str(e))
        return _error("TEXT_CHAT_STREAM_BOOTSTRAP_FAILED", "流式文本对话启动失败，请稍后重试", 500)

@app.route('/api/chat/voice', methods=['POST'])
def chat_voice():
    """语音对话接口"""
    max_audio_bytes = int(os.getenv('MAX_VOICE_BYTES', str(10 * 1024 * 1024)))
    max_audio_seconds = float(os.getenv('MAX_VOICE_SECONDS', '60'))
    allowed_audio_ext = {"wav", "mp3", "m4a", "aac", "ogg", "webm", "flac", "opus"}
    try:
        user_id_raw = request.form.get('user_id')
        user_id = _normalize_user_id(user_id_raw)
        audio_file = request.files.get('audio_file')
        conversation_id = request.form.get('conversation_id')
        recognition_only = request.form.get('recognition_only')
        chat_mode = _resolve_chat_mode(request.form.get('chat_mode'))
        client_audio_diagnostics = _extract_client_audio_diagnostics(request.form)
        
        # Log parameters for debugging
        _log(logging.INFO, "chat_voice_request", 
             user_id_raw=user_id_raw, 
             user_id_normalized=user_id, 
             audio_file=audio_file.filename if audio_file else None,
             voice_id=request.form.get('voice_id'),
             speed=request.form.get('speed'),
             volume=request.form.get('volume'),
             beam_size=request.form.get('beam_size'),
             whisper_device=request.form.get('whisper_device'),
             client_audio_diagnostics=json.dumps(client_audio_diagnostics, ensure_ascii=False) if client_audio_diagnostics else None,
        )

        voice_id = request.form.get('voice_id', 'female')
        try:
            speed = float(request.form.get('speed', 1.0))
        except (ValueError, TypeError):
            speed = 1.0
        try:
            volume = float(request.form.get('volume', 1.0))
        except (ValueError, TypeError):
            volume = 1.0
        try:
            beam_size = int(request.form.get('beam_size', os.getenv('WHISPER_BEAM_SIZE', '1')))
        except (ValueError, TypeError):
            beam_size = int(os.getenv('WHISPER_BEAM_SIZE', '1'))
        whisper_device = request.form.get('whisper_device')

        recognition_only_flag = False
        if recognition_only is not None:
            value = str(recognition_only).strip().lower()
            if value in {"1", "true", "yes", "on"}:
                recognition_only_flag = True
        
        # 验证参数
        if not user_id or not audio_file:
            missing = []
            if not user_id: missing.append("user_id")
            if not audio_file: missing.append("audio_file")
            return _error("INVALID_PARAMS", f"请求参数缺失: {', '.join(missing)}", 400, details={"user_id_raw": user_id_raw})
        g.user_id = user_id
        
        # 如果没有提供conversation_id，创建新对话
        if not conversation_id:
            _ensure_runtime_user_exists(user_id)
            conversation = create_conversation(user_id)
            conversation_id = conversation['id']
        
        # 保存上传的语音文件
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S%f')
        file_ext = audio_file.filename.rsplit('.', 1)[1].lower() if audio_file.filename and '.' in audio_file.filename else 'wav'
        if file_ext not in allowed_audio_ext:
            return _error("UNSUPPORTED_AUDIO_TYPE", f"不支持的音频格式: {file_ext}", 400)
        
        audio_file_path = os.path.join(uploads_dir, f"voice_{timestamp}.{file_ext}")
        audio_file.save(audio_file_path)
        temp_audio_paths = {audio_file_path}

        def _track_temp_audio(path):
            if path:
                temp_audio_paths.add(path)

        def _cleanup_temp_audio():
            for temp_path in list(temp_audio_paths):
                try:
                    if temp_path and os.path.exists(temp_path):
                        os.remove(temp_path)
                except Exception:
                    pass

        file_size = os.path.getsize(audio_file_path) if os.path.exists(audio_file_path) else 0
        if file_size <= 0:
            return _error("INVALID_AUDIO_FILE", "音频文件无效，请重试", 400)
        if file_size > max_audio_bytes:
            try:
                os.remove(audio_file_path)
            except Exception:
                pass
            return _error("AUDIO_TOO_LARGE", f"音频文件过大（>{max_audio_bytes // (1024 * 1024)}MB），请缩短录音后重试", 413)
        duration_seconds = get_audio_duration_seconds(audio_file_path)
        if duration_seconds is None:
            try:
                os.remove(audio_file_path)
            except Exception:
                pass
            return _error("AUDIO_DURATION_UNKNOWN", "无法读取音频时长，请检查ffmpeg安装与配置", 400)
        if duration_seconds is not None and duration_seconds > max_audio_seconds:
            try:
                os.remove(audio_file_path)
            except Exception:
                pass
            return _error("AUDIO_TOO_LONG", f"音频时长过长（>{int(max_audio_seconds)}s），请缩短录音后重试", 400)
        
        user_audio_file_name = f"user_voice_{timestamp}.{file_ext}"
        user_audio_file_path = os.path.join(audios_dir, user_audio_file_name)
        user_audio_url = f"/api/audio/{user_audio_file_name}"
        try:
            shutil.copyfile(audio_file_path, user_audio_file_path)
        except Exception as copy_error:
            _log(logging.WARNING, "persist_user_voice_failed", error_code="USER_VOICE_PERSIST_FAILED", details=str(copy_error))
            user_audio_file_name = None
            user_audio_url = None

        recognize_file_path, prepare_meta = prepare_audio_for_asr(audio_file_path)
        prepared_path = recognize_file_path if prepare_meta.get("prepared") else None
        if prepared_path:
            _track_temp_audio(prepared_path)
        prepared_duration = _audio_duration_from_meta(prepare_meta, fallback=duration_seconds)
        min_audio_seconds = float(os.getenv("MIN_VOICE_SECONDS", "0.35"))
        active_profile = prepare_meta.get("profile") or "configured"

        if _should_retry_with_safe_audio(duration_seconds, prepare_meta, client_audio_diagnostics, min_audio_seconds):
            for fallback_profile in ("safe", "raw"):
                candidate_path, candidate_meta = prepare_audio_for_asr(audio_file_path, profile=fallback_profile)
                candidate_prepared_path = candidate_path if candidate_meta.get("prepared") else None
                if candidate_prepared_path:
                    _track_temp_audio(candidate_prepared_path)
                candidate_duration = _audio_duration_from_meta(candidate_meta, fallback=duration_seconds)
                if isinstance(candidate_duration, (int, float)) and candidate_duration >= min_audio_seconds:
                    recognize_file_path = candidate_path
                    prepare_meta = candidate_meta
                    prepared_path = candidate_prepared_path
                    prepared_duration = candidate_duration
                    active_profile = candidate_meta.get("profile") or fallback_profile
                    break

        if prepared_duration is not None and prepared_duration < min_audio_seconds:
            message = "录音太短或几乎没有人声，请靠近麦克风并说完整一句话后再试"
            save_chat_history(user_id, "[语音识别失败]", message, user_input_type='voice', assistant_output_type='text', conversation_id=conversation_id, user_audio_path=user_audio_file_name)
            audio_diagnostics = {
                "duration_seconds": duration_seconds,
                "prepared_duration_seconds": prepared_duration,
                "trimmed": prepare_meta.get("trimmed"),
                "trimmed_seconds": prepare_meta.get("trimmed_seconds"),
                "profile": active_profile,
                "volume": get_audio_volume_stats(prepared_path or audio_file_path),
                "client": client_audio_diagnostics,
            }
            _cleanup_temp_audio()
            return _error("AUDIO_TOO_SHORT", message, 400, details=audio_diagnostics)

        recognition_result = recognize_speech(
            recognize_file_path,
            beam_size=beam_size,
            device_pref=whisper_device,
        )
        user_input_text = recognition_result.get('text', '[无法识别语音]')
        asr_confidence = recognition_result.get('confidence')
        asr_engine = recognition_result.get('engine')
        asr_device_requested = recognition_result.get('device_requested')
        asr_device_used = recognition_result.get('device_used')
        if _is_failed_asr_text(user_input_text):
            retry_plans = [(recognize_file_path, prepare_meta, prepared_path)]
            if active_profile != "safe":
                safe_path, safe_meta = prepare_audio_for_asr(audio_file_path, profile="safe")
                safe_prepared_path = safe_path if safe_meta.get("prepared") else None
                if safe_prepared_path:
                    _track_temp_audio(safe_prepared_path)
                retry_plans.append((safe_path, safe_meta, safe_prepared_path))
            if recognize_file_path != audio_file_path:
                retry_plans.append((audio_file_path, {"prepared": False, "prepared_duration_seconds": duration_seconds, "profile": "raw"}, None))

            seen_retry_keys = set()
            for candidate_path, candidate_meta, candidate_prepared_path in retry_plans:
                retry_key = (candidate_path, candidate_meta.get("profile") if isinstance(candidate_meta, dict) else None)
                if retry_key in seen_retry_keys:
                    continue
                seen_retry_keys.add(retry_key)
                retry_result = recognize_speech(
                    candidate_path,
                    beam_size=beam_size,
                    device_pref=whisper_device,
                    vad_filter=False,
                )
                retry_text = retry_result.get('text', '[无法识别语音]')
                if not _is_failed_asr_text(retry_text):
                    recognition_result = retry_result
                    user_input_text = retry_text
                    asr_confidence = retry_result.get('confidence')
                    asr_engine = retry_result.get('engine')
                    asr_device_requested = retry_result.get('device_requested')
                    asr_device_used = retry_result.get('device_used')
                    recognize_file_path = candidate_path
                    prepare_meta = candidate_meta
                    prepared_path = candidate_prepared_path
                    prepared_duration = _audio_duration_from_meta(candidate_meta, fallback=duration_seconds)
                    active_profile = candidate_meta.get("profile") if isinstance(candidate_meta, dict) else active_profile
                    break

        diagnostics_enabled = os.getenv("AUDIO_DIAGNOSTICS_ENABLED", "1").strip().lower() in {"1", "true", "yes", "on"}
        volume_stats = get_audio_volume_stats(prepared_path or audio_file_path) if diagnostics_enabled else {"available": False, "disabled": True}
        audio_diagnostics = {
            "duration_seconds": duration_seconds,
            "prepared_duration_seconds": prepared_duration,
            "trimmed": prepare_meta.get("trimmed"),
            "trimmed_seconds": prepare_meta.get("trimmed_seconds"),
            "profile": active_profile,
            "volume": volume_stats,
            "client": client_audio_diagnostics,
        }

        if _is_failed_asr_text(user_input_text):
            message = _friendly_asr_message(user_input_text)
            if audio_diagnostics.get("volume", {}).get("level") == "low":
                message = "语音识别失败：检测到输入音量过低，请靠近麦克风或提高输入音量后重试"
            save_chat_history(user_id, "[语音识别失败]", message, user_input_type='voice', assistant_output_type='text', conversation_id=conversation_id, user_audio_path=user_audio_file_name)
            _cleanup_temp_audio()
            return _error("ASR_FAILED", message, 400, details=audio_diagnostics)
        
        # 优化：Whisper large-v3 识别结果通常已经包含标点，直接使用以减少一次 LLM 调用
        # normalized_user_input = normalize_chinese_text(user_input_text, purpose='input')
        normalized_user_input = user_input_text
        
        quality_level = None
        quality_tip = None
        if isinstance(asr_confidence, (int, float)):
            if asr_confidence >= -0.2:
                quality_level = "high"
                quality_tip = "语音清晰，识别结果较为准确。"
            elif asr_confidence >= -0.6:
                quality_level = "medium"
                quality_tip = "语音可理解，但可能存在少量识别误差。"
            else:
                quality_level = "low"
                quality_tip = "语音质量较差，建议放慢语速并靠近麦克风。"
        
        if recognition_only_flag:
            # 仅在纯识别模式下，为了更好的文本体验，可以保留规范化（或者也跳过以求快）
            # 这里为了速度也跳过，如果用户需要规范化，可以手动触发（未来功能）
            _cleanup_temp_audio()
            _cleanup_temp_audio()
            return _success(
                {
                    "user_input_text": normalized_user_input,
                    "assistant_reply": "",
                    "has_audio": False,
                    "audio_url": None,
                    "user_audio_url": user_audio_url,
                    "user_audio_path": user_audio_file_name,
                    "conversation_id": conversation_id,
                    "asr_confidence": asr_confidence,
                    "input_quality": quality_level,
                    "input_quality_tip": quality_tip,
                    "audio_diagnostics": audio_diagnostics,
                    "asr_engine": asr_engine,
                    "asr_device_requested": asr_device_requested,
                    "asr_device_used": asr_device_used,
                    "recognition_only": True,
                },
                200,
                user_input_text=normalized_user_input,
                assistant_reply="",
                has_audio=False,
                audio_url=None,
                user_audio_url=user_audio_url,
                user_audio_path=user_audio_file_name,
                conversation_id=conversation_id,
            )
        
        assistant_reply = _generate_assistant_reply(user_id, normalized_user_input, chat_mode)
        # 优化：LLM 生成的回复通常已经是规范文本，移除第二次 normalize 调用以减少延迟
        # normalized_reply = normalize_chinese_text(assistant_reply, purpose='output')
        normalized_reply = assistant_reply

        if chat_mode == 'offline':
            save_chat_history(
                user_id,
                normalized_user_input,
                normalized_reply,
                user_input_type='voice',
                assistant_output_type='text',
                conversation_id=conversation_id,
                user_audio_path=user_audio_file_name,
            )
            _cleanup_temp_audio()
            return _success(
                {
                    "user_input_text": normalized_user_input,
                    "assistant_reply": normalized_reply,
                    "has_audio": False,
                    "audio_url": None,
                    "user_audio_url": user_audio_url,
                    "user_audio_path": user_audio_file_name,
                    "conversation_id": conversation_id,
                    "asr_confidence": asr_confidence,
                    "input_quality": quality_level,
                    "input_quality_tip": quality_tip,
                    "audio_diagnostics": audio_diagnostics,
                    "asr_engine": asr_engine,
                    "asr_device_requested": asr_device_requested,
                    "asr_device_used": asr_device_used,
                },
                200,
                user_input_text=normalized_user_input,
                assistant_reply=normalized_reply,
                has_audio=False,
                audio_url=None,
                user_audio_url=user_audio_url,
                user_audio_path=user_audio_file_name,
                conversation_id=conversation_id,
            )
        
        # 语音合成
        try:
            audio_file_name = synthesize_speech(normalized_reply, voice_id=voice_id, speed=speed, volume=volume)
            
            save_chat_history(
                user_id,
                normalized_user_input,
                normalized_reply,
                user_input_type='voice',
                assistant_output_type='voice',
                audio_path=audio_file_name,
                conversation_id=conversation_id,
                user_audio_path=user_audio_file_name,
            )
            audio_url = f"/api/audio/{audio_file_name}"
            _cleanup_temp_audio()
            return _success(
                {
                    "user_input_text": normalized_user_input,
                    "assistant_reply": normalized_reply,
                    "has_audio": True,
                    "audio_url": audio_url,
                    "user_audio_url": user_audio_url,
                    "user_audio_path": user_audio_file_name,
                    "conversation_id": conversation_id,
                    "asr_confidence": asr_confidence,
                    "input_quality": quality_level,
                    "input_quality_tip": quality_tip,
                    "audio_diagnostics": audio_diagnostics,
                    "asr_engine": asr_engine,
                    "asr_device_requested": asr_device_requested,
                    "asr_device_used": asr_device_used,
                },
                200,
                user_input_text=normalized_user_input,
                assistant_reply=normalized_reply,
                has_audio=True,
                audio_url=audio_url,
                user_audio_url=user_audio_url,
                user_audio_path=user_audio_file_name,
                conversation_id=conversation_id,
            )
        except Exception as e:
            save_chat_history(
                user_id,
                normalized_user_input,
                normalized_reply,
                user_input_type='voice',
                assistant_output_type='text',
                conversation_id=conversation_id,
                user_audio_path=user_audio_file_name,
            )
            _log(logging.WARNING, "tts_failed", error_code="TTS_FAILED", details=str(e))
            _cleanup_temp_audio()
            return _success(
                {
                    "user_input_text": normalized_user_input,
                    "assistant_reply": normalized_reply,
                    "has_audio": False,
                    "audio_error": "语音合成失败，将返回文本结果",
                    "user_audio_url": user_audio_url,
                    "user_audio_path": user_audio_file_name,
                    "conversation_id": conversation_id,
                    "asr_confidence": asr_confidence,
                    "input_quality": quality_level,
                    "input_quality_tip": quality_tip,
                    "audio_diagnostics": audio_diagnostics,
                    "asr_engine": asr_engine,
                    "asr_device_requested": asr_device_requested,
                    "asr_device_used": asr_device_used,
                },
                200,
                user_input_text=normalized_user_input,
                assistant_reply=normalized_reply,
                has_audio=False,
                user_audio_url=user_audio_url,
                user_audio_path=user_audio_file_name,
                conversation_id=conversation_id,
            )
    except Exception as e:
        _log(logging.ERROR, "chat_voice_failed", error_code="VOICE_CHAT_FAILED", details=str(e))
        return _error("VOICE_CHAT_FAILED", "语音处理失败，请改用文字输入或稍后重试", 500)

@app.route('/api/history', methods=['GET'])
def get_history():
    """获取聊天历史接口"""
    try:
        user_id = _normalize_user_id(request.args.get('user_id'))
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        page = int(request.args.get('page', 1))
        page_size = int(request.args.get('page_size', 10))
        
        history = [_with_audio_urls(item) for item in get_chat_history(user_id, page, page_size)]
        
        return _success({"history": history}, 200, history=history)
    except Exception as e:
        _log(logging.ERROR, "get_history_failed", error_code="GET_HISTORY_FAILED", details=str(e))
        return _error("GET_HISTORY_FAILED", "获取历史记录失败，请稍后重试", 500)

@app.route('/api/history/delete', methods=['POST'])
def delete_history():
    """删除聊天历史接口"""
    try:
        data = request.json
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        user_id = _normalize_user_id(data.get('user_id'))
        record_id = data.get('record_id')
        
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        
        delete_chat_history(user_id, record_id)
        
        # 如果删除了全部历史，清空上下文
        if not record_id:
            clear_user_context(user_id)
        
        return _success({"message": "删除成功"}, 200, message="删除成功")
    except Exception as e:
        _log(logging.ERROR, "delete_history_failed", error_code="DELETE_HISTORY_FAILED", details=str(e))
        return _error("DELETE_HISTORY_FAILED", "删除历史记录失败，请稍后重试", 500)

@app.route('/api/conversations', methods=['POST'])
def create_conversation_api():
    """创建新对话接口"""
    try:
        data = request.json
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        user_id = _normalize_user_id(data.get('user_id'))
        title = data.get('title')
        
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        _ensure_runtime_user_exists(user_id)

        conversation = create_conversation(user_id, title)
        
        return _success({"conversation": conversation}, 200, conversation=conversation)
    except Exception as e:
        _log(logging.ERROR, "create_conversation_failed", error_code="CREATE_CONVERSATION_FAILED", details=str(e))
        return _error("CREATE_CONVERSATION_FAILED", "创建对话失败，请稍后重试", 500)

@app.route('/api/conversations', methods=['GET'])
def get_conversations_api():
    """获取对话列表接口"""
    try:
        user_id = _normalize_user_id(request.args.get('user_id'))
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        page = int(request.args.get('page', 1))
        page_size = int(request.args.get('page_size', 20))
        
        result = get_conversations(user_id, page, page_size)
        
        return _success(result, 200, **result)
    except Exception as e:
        _log(logging.ERROR, "get_conversations_failed", error_code="GET_CONVERSATIONS_FAILED", details=str(e))
        return _error("GET_CONVERSATIONS_FAILED", "获取对话列表失败，请稍后重试", 500)

@app.route('/api/conversations/<conversation_id>', methods=['GET'])
def get_conversation_api(conversation_id):
    """获取对话详情接口"""
    try:
        user_id = _normalize_user_id(request.args.get('user_id'))
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        
        conversation = get_conversation(conversation_id)
        if not conversation:
            return _error("CONVERSATION_NOT_FOUND", "对话不存在", 404)
        
        if conversation['user_id'] != user_id:
            return _error("FORBIDDEN", "无权访问此对话", 403)
        
        messages = [_with_audio_urls(item) for item in get_conversation_messages(conversation_id)]
        
        return _success({"conversation": conversation, "messages": messages}, 200, conversation=conversation, messages=messages)
    except Exception as e:
        _log(logging.ERROR, "get_conversation_failed", error_code="GET_CONVERSATION_FAILED", details=str(e))
        return _error("GET_CONVERSATION_FAILED", "获取对话详情失败，请稍后重试", 500)

@app.route('/api/conversations/<conversation_id>', methods=['DELETE'])
def delete_conversation_api(conversation_id):
    """删除对话接口"""
    try:
        data = request.json
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        user_id = _normalize_user_id(data.get('user_id'))
        
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        
        conversation = get_conversation(conversation_id)
        if not conversation:
            return _error("CONVERSATION_NOT_FOUND", "对话不存在", 404)
        
        if conversation['user_id'] != user_id:
            return _error("FORBIDDEN", "无权删除此对话", 403)
        
        delete_conversation(conversation_id)
        
        return _success({"message": "删除成功"}, 200, message="删除成功")
    except Exception as e:
        _log(logging.ERROR, "delete_conversation_failed", error_code="DELETE_CONVERSATION_FAILED", details=str(e))
        return _error("DELETE_CONVERSATION_FAILED", "删除对话失败，请稍后重试", 500)

@app.route('/api/conversations/<conversation_id>/title', methods=['PUT'])
def update_conversation_title_api(conversation_id):
    """更新对话标题接口"""
    try:
        data = request.json
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        user_id = _normalize_user_id(data.get('user_id'))
        title = data.get('title')
        
        if not user_id or not title:
            return _error("INVALID_PARAMS", "用户ID和标题不能为空", 400)
        g.user_id = user_id
        
        conversation = get_conversation(conversation_id)
        if not conversation:
            return _error("CONVERSATION_NOT_FOUND", "对话不存在", 404)
        
        if conversation['user_id'] != user_id:
            return _error("FORBIDDEN", "无权修改此对话", 403)
        
        update_conversation_title(conversation_id, title)
        
        return _success({"message": "更新成功"}, 200, message="更新成功")
    except Exception as e:
        _log(logging.ERROR, "update_conversation_title_failed", error_code="UPDATE_CONVERSATION_TITLE_FAILED", details=str(e))
        return _error("UPDATE_CONVERSATION_TITLE_FAILED", "更新对话标题失败，请稍后重试", 500)

@app.route('/api/audio/<filename>', methods=['GET'])
def get_audio(filename):
    """提供音频文件的下载接口"""
    try:
        return send_from_directory(audios_dir, filename)
    except Exception as e:
        _log(logging.WARNING, "get_audio_failed", error_code="AUDIO_NOT_FOUND", details=str(e))
        return _error("AUDIO_NOT_FOUND", "音频文件不存在", 404)

@app.route('/api/synthesize-voice', methods=['POST'])
def synthesize_voice_api():
    """语音合成接口，用于设置页面的测试语音功能"""
    try:
        # 获取请求数据
        data = request.get_json()
        
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        
        # 获取文本和语音设置参数
        text = data.get('text', '')
        voice_id = data.get('voice_id', 'female')  # 默认为女声
        speed = data.get('speed', 1.0)  # 默认为正常语速
        volume = data.get('volume', 1.0)  # 默认为正常音量
        
        # 验证参数
        if not text or len(text.strip()) == 0:
            return _error("INVALID_PARAMS", "文本内容不能为空", 400)
        
        # 调用语音合成函数，传递语音设置参数
        audio_file_name = synthesize_speech(text, voice_id=voice_id, speed=speed, volume=volume)
        
        # 返回音频URL
        audio_url = f"/api/audio/{audio_file_name}"
        return _success({"audio_url": audio_url}, 200, audio_url=audio_url)
    except Exception as e:
        _log(logging.ERROR, "synthesize_voice_failed", error_code="SYNTHESIZE_FAILED", details=str(e))
        return _error("SYNTHESIZE_FAILED", "语音合成失败，请稍后重试", 500)

@app.route('/api/clear_context', methods=['POST'])
def clear_context():
    """清空对话上下文接口"""
    try:
        data = request.json
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        user_id = _normalize_user_id(data.get('user_id'))
        
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        
        clear_user_context(user_id)
        
        return _success({"message": "上下文已清空"}, 200, message="上下文已清空")
    except Exception as e:
        _log(logging.ERROR, "clear_context_failed", error_code="CLEAR_CONTEXT_FAILED", details=str(e))
        return _error("CLEAR_CONTEXT_FAILED", "清空上下文失败，请稍后重试", 500)

@app.route('/api/chat/file', methods=['POST'])
def file_analysis():
    """文件分析接口 - 处理文件上传并返回分析结果"""
    max_file_bytes = int(os.getenv('MAX_FILE_BYTES', str(8 * 1024 * 1024)))
    allowed_mime_types = {
        "text/plain",
        "text/markdown",
        "application/json",
        "text/csv",
        "application/pdf",
        "image/png",
        "image/jpeg",
        "image/webp",
        "audio/wav",
        "audio/x-wav",
        "audio/mpeg",
        "audio/mp4",
        "audio/aac",
        "audio/ogg",
        "audio/webm",
        "audio/flac",
    }
    allowed_ext = {
        "txt",
        "md",
        "json",
        "csv",
        "pdf",
        "png",
        "jpg",
        "jpeg",
        "webp",
        "wav",
        "mp3",
        "m4a",
        "aac",
        "ogg",
        "webm",
        "flac",
    }
    try:
        # 获取用户ID和文件
        user_id = _normalize_user_id(request.form.get('user_id'))
        file = request.files.get('file')
        filename = request.form.get('filename') or (file.filename if file else None)
        filetype = request.form.get('filetype', 'application/octet-stream')
        
        # 验证文件
        if not file:
            return _error("INVALID_PARAMS", "文件不能为空", 400)
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        actual_type = (file.mimetype or filetype or "application/octet-stream").split(";", 1)[0].strip().lower()
        if actual_type not in allowed_mime_types:
            return _error("UNSUPPORTED_FILE_TYPE", "不支持的文件类型", 400)
        file_ext = ""
        if filename and "." in filename:
            file_ext = filename.rsplit('.', 1)[1].lower()
        if not file_ext or file_ext not in allowed_ext:
            return _error("UNSUPPORTED_FILE_EXT", "不支持的文件格式", 400)
        
        # 保存上传的文件
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S%f')
        
        # 生成安全的文件名
        safe_filename = f"file_{timestamp}.{file_ext}"
        file_path = os.path.join(files_dir, safe_filename)
        file.save(file_path)
        
        # 获取文件信息
        file_size = os.path.getsize(file_path)
        if file_size > max_file_bytes:
            try:
                os.remove(file_path)
            except Exception:
                pass
            return _error("FILE_TOO_LARGE", f"文件过大（>{max_file_bytes // (1024 * 1024)}MB），请缩小后重试", 413)
        
        # 根据文件类型生成分析结果
        if actual_type.startswith('text/') or actual_type in {"application/json", "text/csv"}:
            # 读取文本文件内容
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read(500)  # 读取前500个字符作为预览
                analysis_result = f"已分析文本文件 {filename}，大小 {file_size} 字节。内容预览：{content}..."
            except UnicodeDecodeError:
                analysis_result = f"已分析文件 {filename}，大小 {file_size} 字节。文件内容为二进制格式。"
        elif actual_type.startswith('image/'):
            analysis_result = f"已分析图片文件 {filename}，格式 {actual_type.split('/')[1]}，大小 {file_size} 字节。"
        elif actual_type.startswith('audio/'):
            analysis_result = f"已分析音频文件 {filename}，格式 {actual_type.split('/')[1]}，大小 {file_size} 字节。"
        else:
            analysis_result = f"已分析文件 {filename}，类型 {actual_type}，大小 {file_size} 字节。"
        
        # 保存到聊天历史
        save_chat_history(user_id, f"上传文件: {filename}", analysis_result, user_input_type='file', assistant_output_type='text')
        
        return _success(
            {
                "analysis_result": analysis_result,
                "file_info": {
                    "name": filename,
                    "type": actual_type,
                    "size": file_size,
                },
            },
            200,
            analysis_result=analysis_result,
        )
    except Exception as e:
        _log(logging.ERROR, "file_analysis_failed", error_code="FILE_ANALYSIS_FAILED", details=str(e))
        return _error("FILE_ANALYSIS_FAILED", "文件处理失败，请稍后重试", 500)

# 健康检查接口
@app.route('/api/health', methods=['GET'])
def health_check():
    return _success({"status": "healthy"}, 200, status="healthy")


@app.route('/api/asr/status', methods=['GET'])
def asr_status():
    return _success(get_asr_runtime_status(device_pref=request.args.get('device')), 200)

# 知识库相关API
@app.route('/api/knowledge', methods=['GET'])
def get_all_knowledge():
    """获取所有知识库条目"""
    try:
        user_id = _normalize_user_id(request.args.get('user_id'))
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        entries = get_all_knowledge_entries(user_id=user_id)
        return _success({"entries": entries}, 200, entries=entries)
    except Exception as e:
        _log(logging.ERROR, "get_all_knowledge_failed", error_code="KNOWLEDGE_LIST_FAILED", details=str(e))
        return _error("KNOWLEDGE_LIST_FAILED", "获取知识库失败，请稍后重试", 500)

@app.route('/api/knowledge/stream', methods=['GET'])
def knowledge_stream():
    try:
        user_id = _normalize_user_id(request.args.get('user_id'))
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id

        client_id = str(uuid.uuid4())
        client_queue = sse_manager.register_client(client_id, user_id)

        def gen():
            try:
                entries = get_all_knowledge_entries(user_id=user_id)
                last_revision = get_knowledge_revision()
                event = Event(EventType.SNAPSHOT, {"entries": entries})
                yield sse_manager.generate_sse_data(event)

                while True:
                    try:
                        event = client_queue.get(timeout=2.0)
                        if event:
                            last_revision = get_knowledge_revision()
                            yield sse_manager.generate_sse_data(event)
                    except Exception:
                        current_revision = get_knowledge_revision()
                        if current_revision != last_revision:
                            last_revision = current_revision
                            entries = get_all_knowledge_entries(user_id=user_id)
                            yield sse_manager.generate_sse_data(Event(EventType.SNAPSHOT, {"entries": entries}))
                        else:
                            ping_event = sse_manager.create_ping_event()
                            yield sse_manager.generate_sse_data(ping_event)
            finally:
                sse_manager.unregister_client(client_id, user_id)

        headers = {
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
        return Response(stream_with_context(gen()), headers=headers, mimetype="text/event-stream")
    except Exception as e:
        _log(logging.ERROR, "knowledge_stream_failed", error_code="KNOWLEDGE_STREAM_FAILED", details=str(e))
        return _error("KNOWLEDGE_STREAM_FAILED", "建立同步通道失败，请稍后重试", 500)

@app.route('/api/knowledge', methods=['POST'])
def add_knowledge():
    """添加新的知识库条目"""
    try:
        # 手动解析JSON以确保UTF-8编码
        raw_data = request.get_data()
        if not raw_data:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        
        data = json.loads(raw_data.decode('utf-8'))
        
        title = data.get('title')
        content = data.get('content')
        category = data.get('category')
        tags = data.get('tags', [])
        created_at = data.get('createdAt') or data.get('created_at')
        updated_at = data.get('updatedAt') or data.get('updated_at')
        user_id = _normalize_user_id(data.get('user_id'))
        
        # 验证参数
        if not title or not content:
            return _error("INVALID_PARAMS", "标题和内容不能为空", 400)
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        
        new_entry = add_knowledge_entry(
            user_id=user_id,
            title=title,
            content=content,
            tags=tags,
            category=category,
            created_at=created_at,
            updated_at=updated_at,
        )
        _push_knowledge_snapshot(user_id)
        return _success({"entry": new_entry}, 200, entry=new_entry)
    except Exception as e:
        _log(logging.ERROR, "add_knowledge_failed", error_code="KNOWLEDGE_ADD_FAILED", details=str(e))
        return _error("KNOWLEDGE_ADD_FAILED", "添加知识失败，请稍后重试", 500)

@app.route('/api/knowledge/<entry_id>', methods=['GET'])
def get_knowledge(entry_id):
    """获取单个知识库条目"""
    try:
        user_id = _normalize_user_id(request.args.get('user_id'))
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        entry = get_knowledge_entry(entry_id, user_id=user_id)
        if entry:
            return _success({"entry": entry}, 200, entry=entry)
        return _error("NOT_FOUND", "条目不存在", 404)
    except Exception as e:
        _log(logging.ERROR, "get_knowledge_failed", error_code="KNOWLEDGE_GET_FAILED", details=str(e))
        return _error("KNOWLEDGE_GET_FAILED", "获取知识失败，请稍后重试", 500)

@app.route('/api/knowledge/<entry_id>', methods=['PUT'])
def update_knowledge(entry_id):
    """更新知识库条目"""
    try:
        data = request.json
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        title = data.get('title')
        content = data.get('content')
        tags = data.get('tags')
        category = data.get('category')
        user_id = _normalize_user_id(data.get('user_id'))
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        
        updated_entry = update_knowledge_entry(entry_id, user_id=user_id, title=title, content=content, tags=tags, category=category)
        if updated_entry:
            _push_knowledge_snapshot(user_id)
            return _success({"entry": updated_entry}, 200, entry=updated_entry)
        return _error("NOT_FOUND", "条目不存在", 404)
    except Exception as e:
        _log(logging.ERROR, "update_knowledge_failed", error_code="KNOWLEDGE_UPDATE_FAILED", details=str(e))
        return _error("KNOWLEDGE_UPDATE_FAILED", "更新知识失败，请稍后重试", 500)

@app.route('/api/knowledge/<entry_id>', methods=['DELETE'])
def delete_knowledge(entry_id):
    """删除知识库条目"""
    try:
        user_id = _normalize_user_id(request.args.get('user_id'))
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        success = delete_knowledge_entry(entry_id, user_id=user_id)
        if success:
            _push_knowledge_snapshot(user_id)
            return _success({"message": "删除成功"}, 200, message="删除成功")
        return _error("NOT_FOUND", "条目不存在", 404)
    except Exception as e:
        _log(logging.ERROR, "delete_knowledge_failed", error_code="KNOWLEDGE_DELETE_FAILED", details=str(e))
        return _error("KNOWLEDGE_DELETE_FAILED", "删除知识失败，请稍后重试", 500)

@app.route('/api/knowledge/search', methods=['GET'])
def search_knowledge():
    """搜索知识库条目"""
    try:
        keyword = request.args.get('keyword', '')
        if not keyword:
            return _error("INVALID_PARAMS", "搜索关键词不能为空", 400)
        user_id = _normalize_user_id(request.args.get('user_id'))
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        results = search_knowledge_entries(keyword, user_id=user_id)
        return _success({"results": results}, 200, results=results)
    except Exception as e:
        _log(logging.ERROR, "search_knowledge_failed", error_code="KNOWLEDGE_SEARCH_FAILED", details=str(e))
        return _error("KNOWLEDGE_SEARCH_FAILED", "搜索知识失败，请稍后重试", 500)

@app.route('/api/knowledge/statistics', methods=['GET'])
def knowledge_statistics():
    """获取知识库统计信息"""
    try:
        user_id = _normalize_user_id(request.args.get('user_id'))
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        statistics = get_knowledge_statistics(user_id=user_id)
        return _success({"statistics": statistics}, 200, statistics=statistics)
    except Exception as e:
        _log(logging.ERROR, "knowledge_statistics_failed", error_code="KNOWLEDGE_STATS_FAILED", details=str(e))
        return _error("KNOWLEDGE_STATS_FAILED", "获取统计失败，请稍后重试", 500)


# 提醒历史记录相关API
@app.route('/api/reminders/history', methods=['GET'])
def get_reminders_history():
    """获取提醒历史记录"""
    try:
        user_id = _normalize_user_id(request.args.get('user_id'))
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        page = int(request.args.get('page', 1))
        page_size = int(request.args.get('page_size', 20))
        
        history = db_get_reminder_history(user_id, page, page_size)
        return _success({"history": history}, 200, history=history)
    except Exception as e:
        _log(logging.ERROR, "get_reminders_history_failed", error_code="GET_REMINDERS_HISTORY_FAILED", details=str(e))
        return _error("GET_REMINDERS_HISTORY_FAILED", "获取提醒历史失败，请稍后重试", 500)


@app.route('/api/reminders/history', methods=['POST'])
def create_reminder_history():
    """保存提醒历史记录"""
    try:
        data = request.json
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        user_id = _normalize_user_id(data.get('user_id'))
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        
        title = data.get('title')
        description = data.get('description')
        reminder_time = data.get('reminder_time')
        repeat_type = data.get('repeat_type', 'none')
        enable_sound = data.get('enable_sound', True)
        
        if not title or not reminder_time:
            return _error("INVALID_PARAMS", "标题和时间不能为空", 400)
        
        record_id = db_save_reminder_history(
            user_id=user_id,
            title=title,
            description=description,
            reminder_time=reminder_time,
            repeat_type=repeat_type,
            enable_sound=enable_sound,
            status='completed'
        )
        return _success({"id": record_id, "message": "保存成功"}, 200, id=record_id, message="保存成功")
    except Exception as e:
        _log(logging.ERROR, "save_reminder_history_failed", error_code="SAVE_REMINDER_HISTORY_FAILED", details=str(e))
        return _error("SAVE_REMINDER_HISTORY_FAILED", "保存提醒历史失败，请稍后重试", 500)


@app.route('/api/reminders/history', methods=['DELETE'])
def remove_reminder_history():
    """删除提醒历史记录"""
    try:
        data = request.json
        if data is None:
            return _error("INVALID_REQUEST", "请求数据不能为空", 400)
        user_id = _normalize_user_id(data.get('user_id'))
        record_id = data.get('record_id')
        
        if not user_id:
            return _error("INVALID_PARAMS", "用户ID不能为空", 400)
        g.user_id = user_id
        
        if record_id:
            db_delete_reminder_history(user_id, record_id)
        else:
            db_clear_reminder_history(user_id)
        
        return _success({"message": "删除成功"}, 200, message="删除成功")
    except Exception as e:
        _log(logging.ERROR, "delete_reminder_history_failed", error_code="DELETE_REMINDER_HISTORY_FAILED", details=str(e))
        return _error("DELETE_REMINDER_HISTORY_FAILED", "删除提醒历史失败，请稍后重试", 500)


def _resolve_whisper_preload_mode(debug=False):
    raw_mode = str(os.getenv('WHISPER_PRELOAD_MODE', '')).strip().lower()
    if raw_mode in {'blocking', 'sync', 'foreground'}:
        return 'blocking'
    if raw_mode in {'background', 'async'}:
        return 'background'
    if raw_mode in {'off', 'none', 'disabled', '0', 'false', 'no'}:
        return 'off'
    return 'background' if debug else 'blocking'


def _run_whisper_preload():
    from voice_processor import preload_model

    model_name = (os.getenv('WHISPER_MODEL') or 'base').strip() or 'base'
    logger.info("whisper_preload_started", extra={"whisper_model": model_name})
    try:
        if preload_model():
            logger.info("whisper_preload_completed", extra={"whisper_model": model_name})
        else:
            logger.warning("whisper_preload_failed", extra={"whisper_model": model_name})
    except Exception as exc:
        logger.exception(
            "whisper_preload_crashed",
            extra={"whisper_model": model_name, "details": str(exc)},
        )


def run_server(host=None, port=5100, debug=None, use_reloader=False):
    host = host or os.getenv('HOST', '0.0.0.0')
    port = int(port or 5100)
    if debug is None:
        debug_env = os.getenv('FLASK_DEBUG', '').strip().lower()
        debug = debug_env in ('1', 'true', 'yes', 'on')
    preload_mode = _resolve_whisper_preload_mode(debug=debug)

    logger.info(
        "server_starting",
        extra={
            "host": host,
            "port": port,
            "whisper_model": os.getenv('WHISPER_MODEL', 'base'),
            "whisper_preload_mode": preload_mode,
            "debug": debug,
            "use_reloader": use_reloader,
        },
    )

    _ensure_port_available(host, port)
    
    try:
        sse_manager.start()
        logger.info("sse_manager_started")
        get_all_knowledge_entries(user_id=ADMIN_USER_ID)
        logger.info("knowledge_json_ready", extra={"file_path": get_knowledge_file_path()})

        if preload_mode == 'blocking':
            _run_whisper_preload()
        elif preload_mode == 'background':
            threading.Thread(
                target=_run_whisper_preload,
                name='whisper-preload',
                daemon=True,
            ).start()
            logger.info("whisper_preload_scheduled")
        else:
            logger.info("whisper_preload_skipped")

        app.run(host=host, port=port, debug=debug, use_reloader=use_reloader)
    except OSError as exc:
        logger.error(
            "server_start_failed",
            extra={
                "host": host,
                "port": port,
                "error_code": "PORT_START_FAILED",
                "details": str(exc),
            },
        )
        sys.stderr.write(
            f"\n[ERROR] 服务启动失败，可能是端口冲突或权限问题，请检查后重试。\n"
        )
        sys.exit(1)
    finally:
        sse_manager.stop()
