import json
import os
from datetime import datetime

import pymysql
from dotenv import load_dotenv

base_dir = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(base_dir, '.env'))


def _db_config():
    return {
        'host': os.getenv('KNOWLEDGE_DB_HOST', '127.0.0.1'),
        'port': int(os.getenv('KNOWLEDGE_DB_PORT', '3306')),
        'user': os.getenv('KNOWLEDGE_DB_USER', 'root'),
        'password': os.getenv('KNOWLEDGE_DB_PASSWORD', ''),
        'database': os.getenv('KNOWLEDGE_DB_NAME', 'yuyinrobot'),
        'charset': os.getenv('KNOWLEDGE_DB_CHARSET', 'utf8mb4'),
    }


def _get_conn():
    return pymysql.connect(
        **_db_config(),
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )


def _now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def _ensure_column(cursor, table_name, column_name, column_definition):
    cursor.execute(f"SHOW COLUMNS FROM {table_name} LIKE %s", (column_name,))
    if cursor.fetchone():
        return
    cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}")


def _json_default(value):
    from datetime import date as _date

    if isinstance(value, (datetime, _date)):
        return value.isoformat()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _safe_json_dumps(payload):
    return json.dumps(payload, ensure_ascii=False, default=_json_default)


def _normalize_updated_at_for_compare(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value).strip()


def init_db():
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id VARCHAR(128) PRIMARY KEY,
                    nickname VARCHAR(255),
                    avatar_url VARCHAR(1024),
                    email VARCHAR(255),
                    phone VARCHAR(64),
                    password_hash VARCHAR(255) NOT NULL,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL,
                    last_login_at DATETIME,
                    disabled TINYINT(1) NOT NULL DEFAULT 0,
                    INDEX idx_users_email (email),
                    INDEX idx_users_created_at (created_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id VARCHAR(128) PRIMARY KEY,
                    user_id VARCHAR(128) NOT NULL,
                    title VARCHAR(255) NOT NULL,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL,
                    INDEX idx_conversations_user_updated (user_id, updated_at),
                    CONSTRAINT fk_conversations_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_history (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    user_id VARCHAR(128) NOT NULL,
                    user_input LONGTEXT NOT NULL,
                    assistant_output LONGTEXT NOT NULL,
                    timestamp DATETIME NOT NULL,
                    user_input_type VARCHAR(32) DEFAULT 'text',
                    assistant_output_type VARCHAR(32) DEFAULT 'text',
                    audio_path VARCHAR(1024) DEFAULT NULL,
                    user_audio_path VARCHAR(1024) DEFAULT NULL,
                    conversation_id VARCHAR(128) DEFAULT NULL,
                    INDEX idx_chat_user_time (user_id, timestamp),
                    INDEX idx_chat_conversation_time (conversation_id, timestamp),
                    CONSTRAINT fk_chat_conversation FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE SET NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            _ensure_column(cursor, 'chat_history', 'user_audio_path', 'VARCHAR(1024) DEFAULT NULL AFTER audio_path')
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS bot_profile (
                    id INT PRIMARY KEY,
                    name VARCHAR(255),
                    avatar_url VARCHAR(1024),
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS change_logs (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    actor_id VARCHAR(128),
                    entity_type VARCHAR(128) NOT NULL,
                    entity_id VARCHAR(128) NOT NULL,
                    action VARCHAR(64) NOT NULL,
                    before_json LONGTEXT,
                    after_json LONGTEXT,
                    created_at DATETIME NOT NULL,
                    INDEX idx_change_logs_entity (entity_type, entity_id, id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS user_theme (
                    user_id VARCHAR(128) PRIMARY KEY,
                    r INT NOT NULL,
                    g INT NOT NULL,
                    b INT NOT NULL,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL,
                    CONSTRAINT fk_user_theme_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS reminder_history (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    user_id VARCHAR(128) NOT NULL,
                    title VARCHAR(255) NOT NULL,
                    description TEXT,
                    reminder_time DATETIME NOT NULL,
                    repeat_type VARCHAR(32) DEFAULT 'none',
                    enable_sound TINYINT(1) DEFAULT 1,
                    status VARCHAR(32) DEFAULT 'completed',
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL,
                    INDEX idx_reminder_user_time (user_id, reminder_time),
                    INDEX idx_reminder_status (status)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            now = _now()
            cursor.execute(
                """
                INSERT INTO bot_profile (id, name, avatar_url, created_at, updated_at)
                VALUES (1, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE id = id
                """,
                ('智能语音助手', '/assets/avatars/bots/default.svg', now, now),
            )
        conn.commit()
    finally:
        conn.close()


def get_chat_history(user_id, page=1, page_size=10):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            offset = (int(page) - 1) * int(page_size)
            cursor.execute(
                """
                SELECT id, user_input, assistant_output, timestamp, user_input_type, assistant_output_type, audio_path, user_audio_path
                FROM chat_history
                WHERE user_id = %s
                ORDER BY timestamp DESC
                LIMIT %s OFFSET %s
                """,
                (user_id, int(page_size), int(offset)),
            )
            rows = cursor.fetchall() or []
            return rows
    finally:
        conn.close()


def delete_chat_history(user_id, record_id=None):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            if record_id:
                cursor.execute('DELETE FROM chat_history WHERE user_id = %s AND id = %s', (user_id, record_id))
            else:
                cursor.execute('DELETE FROM chat_history WHERE user_id = %s', (user_id,))
        conn.commit()
    finally:
        conn.close()


def _row_user(row):
    if not row:
        return None
    row['disabled'] = bool(row.get('disabled')) if row.get('disabled') is not None else False
    return row


def get_user_by_id(user_id):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, nickname, avatar_url, email, phone, password_hash, created_at, updated_at, last_login_at, disabled
                FROM users WHERE id = %s
                """,
                (user_id,),
            )
            return _row_user(cursor.fetchone())
    finally:
        conn.close()


def list_users(limit=100, offset=0):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, nickname, avatar_url, email, phone, password_hash, created_at, updated_at, last_login_at, disabled
                FROM users
                ORDER BY created_at DESC
                LIMIT %s OFFSET %s
                """,
                (int(limit), int(offset)),
            )
            rows = cursor.fetchall() or []
            return [_row_user(row) for row in rows]
    finally:
        conn.close()


def get_user_by_email(email):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, nickname, avatar_url, email, phone, password_hash, created_at, updated_at, last_login_at, disabled
                FROM users WHERE email = %s
                """,
                (email,),
            )
            return _row_user(cursor.fetchone())
    finally:
        conn.close()


def create_user(user_id, password_hash, nickname=None, email=None, phone=None, avatar_url=None, disabled=False):
    now = _now()
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO users (id, nickname, avatar_url, email, phone, password_hash, created_at, updated_at, last_login_at, disabled)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (user_id, nickname, avatar_url, email, phone, password_hash, now, now, now, 1 if disabled else 0),
            )
        conn.commit()
    finally:
        conn.close()


def update_user_login_time(user_id):
    now = _now()
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('UPDATE users SET last_login_at = %s, updated_at = %s WHERE id = %s', (now, now, user_id))
        conn.commit()
    finally:
        conn.close()


def update_user_profile(user_id, nickname=None, email=None, phone=None, avatar_url=None, base_updated_at=None):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT nickname, avatar_url, email, phone, updated_at FROM users WHERE id = %s', (user_id,))
            row = cursor.fetchone()
            if not row:
                return None, None
            current_updated_at = row.get('updated_at')
            base_norm = _normalize_updated_at_for_compare(base_updated_at)
            current_norm = _normalize_updated_at_for_compare(current_updated_at)
            if base_norm and current_norm and base_norm != current_norm:
                return None, {
                    'nickname': row.get('nickname'),
                    'avatar_url': row.get('avatar_url'),
                    'email': row.get('email'),
                    'phone': row.get('phone'),
                    'updated_at': current_updated_at,
                }
            next_nickname = nickname if nickname is not None else row.get('nickname')
            next_avatar_url = avatar_url if avatar_url is not None else row.get('avatar_url')
            next_email = email if email is not None else row.get('email')
            next_phone = phone if phone is not None else row.get('phone')
            now = _now()
            cursor.execute(
                'UPDATE users SET nickname = %s, avatar_url = %s, email = %s, phone = %s, updated_at = %s WHERE id = %s',
                (next_nickname, next_avatar_url, next_email, next_phone, now, user_id),
            )
        conn.commit()
        return {
            'nickname': next_nickname,
            'avatar_url': next_avatar_url,
            'email': next_email,
            'phone': next_phone,
            'updated_at': now,
        }, None
    finally:
        conn.close()


def update_user_password(user_id, password_hash):
    now = _now()
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('UPDATE users SET password_hash = %s, updated_at = %s WHERE id = %s', (password_hash, now, user_id))
        conn.commit()
    finally:
        conn.close()


def set_user_disabled(user_id, disabled):
    now = _now()
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('UPDATE users SET disabled = %s, updated_at = %s WHERE id = %s', (1 if disabled else 0, now, user_id))
        conn.commit()
    finally:
        conn.close()


def delete_user(user_id):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('DELETE FROM chat_history WHERE user_id = %s', (user_id,))
            cursor.execute('DELETE FROM conversations WHERE user_id = %s', (user_id,))
            cursor.execute('DELETE FROM user_theme WHERE user_id = %s', (user_id,))
            cursor.execute('DELETE FROM users WHERE id = %s', (user_id,))
            deleted = cursor.rowcount
        conn.commit()
        return deleted > 0
    finally:
        conn.close()


def get_user_theme(user_id):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT r, g, b, created_at, updated_at FROM user_theme WHERE user_id = %s', (user_id,))
            row = cursor.fetchone()
            if not row:
                return None
            return {
                'theme_rgb': {'r': row.get('r'), 'g': row.get('g'), 'b': row.get('b')},
                'created_at': row.get('created_at'),
                'updated_at': row.get('updated_at'),
            }
    finally:
        conn.close()


def upsert_user_theme(user_id, theme_rgb):
    r = int(theme_rgb.get('r'))
    g = int(theme_rgb.get('g'))
    b = int(theme_rgb.get('b'))
    now = _now()
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT r, g, b, created_at, updated_at FROM user_theme WHERE user_id = %s', (user_id,))
            row = cursor.fetchone()
            before = None
            if row:
                before = {
                    'theme_rgb': {'r': row.get('r'), 'g': row.get('g'), 'b': row.get('b')},
                    'created_at': row.get('created_at'),
                    'updated_at': row.get('updated_at'),
                }
            cursor.execute(
                """
                INSERT INTO user_theme (user_id, r, g, b, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE r = VALUES(r), g = VALUES(g), b = VALUES(b), updated_at = VALUES(updated_at)
                """,
                (user_id, r, g, b, now, now),
            )
        conn.commit()
        return {
            'theme_rgb': {'r': r, 'g': g, 'b': b},
            'created_at': before.get('created_at') if before else now,
            'updated_at': now,
        }, before
    finally:
        conn.close()


def delete_user_theme(user_id):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT r, g, b, created_at, updated_at FROM user_theme WHERE user_id = %s', (user_id,))
            row = cursor.fetchone()
            before = None
            if row:
                before = {
                    'theme_rgb': {'r': row.get('r'), 'g': row.get('g'), 'b': row.get('b')},
                    'created_at': row.get('created_at'),
                    'updated_at': row.get('updated_at'),
                }
            deleted = cursor.execute('DELETE FROM user_theme WHERE user_id = %s', (user_id,))
        conn.commit()
        return deleted, before
    finally:
        conn.close()


def get_user_statistics(user_id):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT COUNT(1) AS total_chats, MIN(timestamp) AS first_chat_at, MAX(timestamp) AS last_chat_at FROM chat_history WHERE user_id = %s', (user_id,))
            row = cursor.fetchone() or {}
            cursor.execute(
                'SELECT user_input_type, COUNT(1) AS c FROM chat_history WHERE user_id = %s GROUP BY user_input_type',
                (user_id,),
            )
            type_counts_rows = cursor.fetchall() or []
            type_counts = {}
            for item in type_counts_rows:
                type_counts[item.get('user_input_type') or 'unknown'] = int(item.get('c') or 0)
            return {
                'total_chats': int(row.get('total_chats') or 0),
                'first_chat_at': row.get('first_chat_at'),
                'last_chat_at': row.get('last_chat_at'),
                'by_input_type': type_counts,
            }
    finally:
        conn.close()


def get_user_recent_history(user_id, limit=20):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, user_input, assistant_output, timestamp, user_input_type, assistant_output_type, user_audio_path
                FROM chat_history
                WHERE user_id = %s
                ORDER BY timestamp DESC
                LIMIT %s
                """,
                (user_id, int(limit)),
            )
            return cursor.fetchall() or []
    finally:
        conn.close()


def get_user_backup_payload(user_id):
    user = get_user_by_id(user_id)
    if not user:
        return None
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, user_input, assistant_output, timestamp, user_input_type, assistant_output_type, audio_path, user_audio_path
                FROM chat_history
                WHERE user_id = %s
                ORDER BY timestamp ASC
                """,
                (user_id,),
            )
            history_rows = cursor.fetchall() or []
            return {'user': user, 'chat_history': history_rows}
    finally:
        conn.close()


def migrate_chat_history(source_user_id, target_user_id):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            affected = cursor.execute('UPDATE chat_history SET user_id = %s WHERE user_id = %s', (target_user_id, source_user_id))
        conn.commit()
        return affected
    finally:
        conn.close()


def _ensure_singleton_bot_profile(cursor):
    now = _now()
    cursor.execute(
        """
        INSERT INTO bot_profile (id, name, avatar_url, created_at, updated_at)
        VALUES (1, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE id = id
        """,
        ('智能语音助手', '/assets/avatars/bots/default.svg', now, now),
    )


def get_bot_profile():
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            _ensure_singleton_bot_profile(cursor)
            cursor.execute('SELECT name, avatar_url, created_at, updated_at FROM bot_profile WHERE id = 1')
            row = cursor.fetchone() or {}
            conn.commit()
            return {
                'name': row.get('name') or '智能语音助手',
                'avatar_url': row.get('avatar_url') or '/assets/avatars/bots/default.svg',
                'created_at': row.get('created_at'),
                'updated_at': row.get('updated_at'),
            }
    finally:
        conn.close()


def record_change_log(actor_id, entity_type, entity_id, action, before_payload=None, after_payload=None):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            _record_change_log_with_cursor(cursor, actor_id, entity_type, entity_id, action, before_payload, after_payload)
        conn.commit()
    finally:
        conn.close()


def _record_change_log_with_cursor(cursor, actor_id, entity_type, entity_id, action, before_payload=None, after_payload=None):
    now = _now()
    before_json = _safe_json_dumps(before_payload) if before_payload is not None else None
    after_json = _safe_json_dumps(after_payload) if after_payload is not None else None
    cursor.execute(
        """
        INSERT INTO change_logs (actor_id, entity_type, entity_id, action, before_json, after_json, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (actor_id, entity_type, str(entity_id), action, before_json, after_json, now),
    )


def update_bot_profile(actor_id, name=None, avatar_url=None, base_updated_at=None):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            _ensure_singleton_bot_profile(cursor)
            cursor.execute('SELECT name, avatar_url, updated_at FROM bot_profile WHERE id = 1')
            row = cursor.fetchone() or {}
            current = {
                'name': row.get('name') or '智能语音助手',
                'avatar_url': row.get('avatar_url') or '/assets/avatars/bots/default.svg',
                'updated_at': row.get('updated_at'),
            }
            base_norm = _normalize_updated_at_for_compare(base_updated_at)
            current_norm = _normalize_updated_at_for_compare(current.get('updated_at'))
            if base_norm and current_norm and base_norm != current_norm:
                return None, current
            next_name = name if name is not None else current.get('name')
            next_avatar_url = avatar_url if avatar_url is not None else current.get('avatar_url')
            now = _now()
            cursor.execute(
                'UPDATE bot_profile SET name = %s, avatar_url = %s, updated_at = %s WHERE id = 1',
                (next_name, next_avatar_url, now),
            )
            _record_change_log_with_cursor(
                cursor,
                actor_id,
                'bot_profile',
                '1',
                'update',
                current,
                {'name': next_name, 'avatar_url': next_avatar_url, 'updated_at': now},
            )
        conn.commit()
        return {'name': next_name, 'avatar_url': next_avatar_url, 'updated_at': now}, None
    finally:
        conn.close()


def list_change_logs(entity_type, entity_id, limit=20, offset=0):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, actor_id, action, before_json, after_json, created_at
                FROM change_logs
                WHERE entity_type = %s AND entity_id = %s
                ORDER BY id DESC
                LIMIT %s OFFSET %s
                """,
                (entity_type, str(entity_id), int(limit), int(offset)),
            )
            rows = cursor.fetchall() or []
            items = []
            for row in rows:
                before_payload = None
                after_payload = None
                if row.get('before_json'):
                    try:
                        before_payload = json.loads(row.get('before_json'))
                    except Exception:
                        before_payload = None
                if row.get('after_json'):
                    try:
                        after_payload = json.loads(row.get('after_json'))
                    except Exception:
                        after_payload = None
                items.append(
                    {
                        'id': row.get('id'),
                        'actor_id': row.get('actor_id'),
                        'action': row.get('action'),
                        'before': before_payload,
                        'after': after_payload,
                        'created_at': row.get('created_at'),
                    }
                )
            return items
    finally:
        conn.close()


def create_conversation(user_id, title=None):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            now = _now()
            conversation_id = f"conv_{int(datetime.now().timestamp() * 1000)}"
            if not title:
                title = f"新对话 {datetime.now().strftime('%m-%d %H:%M')}"
            cursor.execute(
                'INSERT INTO conversations (id, user_id, title, created_at, updated_at) VALUES (%s, %s, %s, %s, %s)',
                (conversation_id, user_id, title, now, now),
            )
        conn.commit()
        return {
            'id': conversation_id,
            'user_id': user_id,
            'title': title,
            'created_at': now,
            'updated_at': now,
        }
    finally:
        conn.close()


def get_conversations(user_id, page=1, page_size=20):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            offset = (int(page) - 1) * int(page_size)
            cursor.execute(
                """
                SELECT id, title, created_at, updated_at
                FROM conversations
                WHERE user_id = %s
                ORDER BY updated_at DESC
                LIMIT %s OFFSET %s
                """,
                (user_id, int(page_size), int(offset)),
            )
            results = cursor.fetchall() or []
            cursor.execute('SELECT COUNT(1) AS total FROM conversations WHERE user_id = %s', (user_id,))
            total = int((cursor.fetchone() or {}).get('total') or 0)
            conversations = [
                {
                    'id': row.get('id'),
                    'title': row.get('title'),
                    'created_at': row.get('created_at'),
                    'updated_at': row.get('updated_at'),
                }
                for row in results
            ]
            return {'conversations': conversations, 'total': total, 'page': page, 'page_size': page_size}
    finally:
        conn.close()


def get_conversation(conversation_id):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT id, user_id, title, created_at, updated_at FROM conversations WHERE id = %s', (conversation_id,))
            return cursor.fetchone()
    finally:
        conn.close()


def get_conversation_messages(conversation_id):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, user_input, assistant_output, timestamp, user_input_type, assistant_output_type, audio_path, user_audio_path
                FROM chat_history
                WHERE conversation_id = %s
                ORDER BY timestamp ASC
                """,
                (conversation_id,),
            )
            return cursor.fetchall() or []
    finally:
        conn.close()


def delete_conversation(conversation_id):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('DELETE FROM chat_history WHERE conversation_id = %s', (conversation_id,))
            cursor.execute('DELETE FROM conversations WHERE id = %s', (conversation_id,))
        conn.commit()
    finally:
        conn.close()


def update_conversation_title(conversation_id, title):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            now = _now()
            cursor.execute('UPDATE conversations SET title = %s, updated_at = %s WHERE id = %s', (title, now, conversation_id))
        conn.commit()
    finally:
        conn.close()


def update_conversation_timestamp(conversation_id):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            now = _now()
            cursor.execute('UPDATE conversations SET updated_at = %s WHERE id = %s', (now, conversation_id))
        conn.commit()
    finally:
        conn.close()


def save_chat_history(
    user_id,
    user_input,
    assistant_output,
    user_input_type='text',
    assistant_output_type='text',
    audio_path=None,
    conversation_id=None,
    user_audio_path=None,
):
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            timestamp = _now()
            if conversation_id:
                cursor.execute(
                    """
                    INSERT INTO chat_history (user_id, user_input, assistant_output, timestamp, user_input_type, assistant_output_type, audio_path, user_audio_path, conversation_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (user_id, user_input, assistant_output, timestamp, user_input_type, assistant_output_type, audio_path, user_audio_path, conversation_id),
                )
                cursor.execute('UPDATE conversations SET updated_at = %s WHERE id = %s', (_now(), conversation_id))
            else:
                cursor.execute(
                    """
                    INSERT INTO chat_history (user_id, user_input, assistant_output, timestamp, user_input_type, assistant_output_type, audio_path, user_audio_path)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (user_id, user_input, assistant_output, timestamp, user_input_type, assistant_output_type, audio_path, user_audio_path),
                )
        conn.commit()
    finally:
        conn.close()


init_db()


# 提醒历史记录相关函数
def save_reminder_history(user_id, title, description, reminder_time, repeat_type='none', enable_sound=True, status='completed'):
    """保存提醒历史记录"""
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            now = _now()
            cursor.execute(
                """
                INSERT INTO reminder_history (user_id, title, description, reminder_time, repeat_type, enable_sound, status, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (user_id, title, description, reminder_time, repeat_type, 1 if enable_sound else 0, status, now, now),
            )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_reminder_history(user_id, page=1, page_size=20):
    """获取用户的提醒历史记录"""
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            offset = (int(page) - 1) * int(page_size)
            cursor.execute(
                """
                SELECT id, user_id, title, description, reminder_time, repeat_type, enable_sound, status, created_at, updated_at
                FROM reminder_history
                WHERE user_id = %s
                ORDER BY reminder_time DESC
                LIMIT %s OFFSET %s
                """,
                (user_id, int(page_size), int(offset)),
            )
            rows = cursor.fetchall() or []
            return rows
    finally:
        conn.close()


def delete_reminder_history(user_id, record_id):
    """删除提醒历史记录"""
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('DELETE FROM reminder_history WHERE user_id = %s AND id = %s', (user_id, record_id))
        conn.commit()
    finally:
        conn.close()


def clear_reminder_history(user_id):
    """清空用户所有提醒历史记录"""
    conn = _get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute('DELETE FROM reminder_history WHERE user_id = %s', (user_id,))
        conn.commit()
    finally:
        conn.close()
