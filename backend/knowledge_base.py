import json
import logging
import os
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pymysql

logger = logging.getLogger("backend.knowledge")

SCHEMA_VERSION = 1
DEFAULT_USER_ID = "default"
GREETING_KEYWORDS = {"你好", "您好", "hi", "hello", "hey"}


class KnowledgeBase:
    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir).resolve()
        self.root_dir = self.base_dir.parent
        self.file_path = self.root_dir / "knowledge.json"
        self.host = os.getenv("KNOWLEDGE_DB_HOST", "127.0.0.1")
        self.port = int(os.getenv("KNOWLEDGE_DB_PORT", "3306"))
        self.user = os.getenv("KNOWLEDGE_DB_USER", "root")
        self.password = os.getenv("KNOWLEDGE_DB_PASSWORD", "")
        self.db_name = os.getenv("KNOWLEDGE_DB_NAME", "yuyinrobot")
        self.charset = os.getenv("KNOWLEDGE_DB_CHARSET", "utf8mb4")
        self._lock = threading.RLock()
        self._initialized = False

    def _now_iso(self) -> str:
        return datetime.now().astimezone().isoformat()

    def _normalize_user_id(self, user_id: Optional[str]) -> str:
        value = str(user_id or DEFAULT_USER_ID).strip()
        return value or DEFAULT_USER_ID

    def _normalize_tags(self, tags: Any) -> List[str]:
        if isinstance(tags, str):
            try:
                parsed = json.loads(tags)
                tags = parsed if isinstance(parsed, list) else [tags]
            except Exception:
                tags = [tags]
        if not isinstance(tags, list):
            return []
        out: List[str] = []
        for tag in tags:
            if isinstance(tag, (str, int, float)):
                text = str(tag).strip()
                if text:
                    out.append(text)
        return out

    def _normalize_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        now_iso = self._now_iso()
        created_at = entry.get("createdAt") or entry.get("created_at") or now_iso
        updated_at = entry.get("updatedAt") or entry.get("updated_at") or created_at
        return {
            "id": str(entry.get("id") or uuid.uuid4()),
            "title": str(entry.get("title") or "").strip(),
            "content": str(entry.get("content") or "").strip(),
            "category": str(entry.get("category") or "").strip(),
            "tags": self._normalize_tags(entry.get("tags")),
            "createdAt": str(created_at),
            "updatedAt": str(updated_at),
        }

    def _entry_with_aliases(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        normalized = self._normalize_entry(entry)
        return {
            **normalized,
            "created_at": normalized["createdAt"],
            "updated_at": normalized["updatedAt"],
        }

    def _scaffold_payload(self) -> Dict[str, Any]:
        now_iso = self._now_iso()
        sample_entry = {
            "id": "entry-001",
            "title": "示例标题",
            "content": "示例内容",
            "category": "常用",
            "tags": ["问候"],
            "createdAt": now_iso,
            "updatedAt": now_iso,
        }
        return {
            "schemaVersion": SCHEMA_VERSION,
            "users": {
                "admin": [sample_entry],
            },
        }

    def _empty_payload(self) -> Dict[str, Any]:
        return {
            "schemaVersion": SCHEMA_VERSION,
            "users": {},
        }

    def _sanitize_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        users = payload.get("users")
        if not isinstance(users, dict):
            users = {}
        normalized_users: Dict[str, List[Dict[str, Any]]] = {}
        for raw_user_id, raw_entries in users.items():
            user_id = self._normalize_user_id(raw_user_id)
            if not isinstance(raw_entries, list):
                normalized_users[user_id] = []
                continue
            entries: List[Dict[str, Any]] = []
            for raw_entry in raw_entries:
                if not isinstance(raw_entry, dict):
                    continue
                normalized = self._normalize_entry(raw_entry)
                if not normalized["id"]:
                    continue
                entries.append(normalized)
            normalized_users[user_id] = entries
        schema_version = payload.get("schemaVersion")
        if not isinstance(schema_version, int) or schema_version <= 0:
            schema_version = SCHEMA_VERSION
        return {
            "schemaVersion": schema_version,
            "users": normalized_users,
        }

    def _load_payload_unlocked(self) -> Dict[str, Any]:
        if not self.file_path.exists():
            return self._empty_payload()
        try:
            raw_text = self.file_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise RuntimeError(f"读取 knowledge.json 失败: {exc}") from exc
        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"knowledge.json 不是合法 JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise ValueError("knowledge.json 顶层必须是对象")
        return self._sanitize_payload(payload)

    def _write_payload_unlocked(self, payload: Dict[str, Any]) -> None:
        normalized = self._sanitize_payload(payload)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.file_path.with_name(f"{self.file_path.name}.{uuid.uuid4().hex}.tmp")
        text = json.dumps(normalized, ensure_ascii=False, indent=2) + "\n"
        try:
            tmp_path.write_text(text, encoding="utf-8")
            os.replace(tmp_path, self.file_path)
        finally:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass

    def _get_legacy_connection(self):
        return pymysql.connect(
            host=self.host,
            port=self.port,
            user=self.user,
            password=self.password,
            database=self.db_name,
            charset=self.charset,
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
        )

    def _migrate_legacy_database_unlocked(self) -> bool:
        conn = None
        try:
            conn = self._get_legacy_connection()
            with conn.cursor() as cursor:
                cursor.execute("SHOW TABLES LIKE 'knowledge_entries'")
                if not cursor.fetchone():
                    return False
                cursor.execute(
                    """
                    SELECT id, user_id, title, content, category, tags_json, created_at, updated_at
                    FROM knowledge_entries
                    ORDER BY user_id ASC, created_at ASC, updated_at ASC, id ASC
                    """
                )
                rows = cursor.fetchall() or []
        except Exception as exc:
            logger.warning("knowledge_legacy_migrate_failed", extra={"details": str(exc)})
            return False
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

        if not rows:
            return False

        payload = self._empty_payload()
        for row in rows:
            normalized = self._normalize_entry(
                {
                    "id": row.get("id"),
                    "title": row.get("title"),
                    "content": row.get("content"),
                    "category": row.get("category"),
                    "tags": row.get("tags_json"),
                    "createdAt": row.get("created_at"),
                    "updatedAt": row.get("updated_at"),
                }
            )
            user_id = self._normalize_user_id(row.get("user_id"))
            payload["users"].setdefault(user_id, []).append(normalized)

        self._write_payload_unlocked(payload)
        logger.info(
            "knowledge_json_migrated",
            extra={
                "details": f"migrated {sum(len(entries) for entries in payload['users'].values())} entries",
                "file_path": str(self.file_path),
            },
        )
        return True

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        with self._lock:
            if self._initialized:
                return
            if not self.file_path.exists():
                migrated = self._migrate_legacy_database_unlocked()
                if not migrated and not self.file_path.exists():
                    self._write_payload_unlocked(self._scaffold_payload())
            else:
                self._load_payload_unlocked()
            self._initialized = True

    def _sorted_entries(self, entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return sorted(
            entries,
            key=lambda item: (
                str(item.get("createdAt") or item.get("created_at") or ""),
                str(item.get("updatedAt") or item.get("updated_at") or ""),
                str(item.get("id") or ""),
            ),
        )

    def get_revision(self) -> int:
        try:
            return self.file_path.stat().st_mtime_ns
        except FileNotFoundError:
            return 0

    def get_file_path(self) -> str:
        self._ensure_initialized()
        return str(self.file_path)

    def get_all_entries(self, user_id: str) -> List[Dict[str, Any]]:
        self._ensure_initialized()
        normalized_user_id = self._normalize_user_id(user_id)
        with self._lock:
            payload = self._load_payload_unlocked()
            entries = payload["users"].get(normalized_user_id, [])
            return [self._entry_with_aliases(entry) for entry in self._sorted_entries(entries)]

    def add_entry(
        self,
        user_id: str,
        title: str,
        content: str,
        tags: Optional[List[str]] = None,
        category: Optional[str] = None,
        created_at: Optional[str] = None,
        updated_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        self._ensure_initialized()
        normalized_user_id = self._normalize_user_id(user_id)
        now_iso = self._now_iso()
        entry = self._normalize_entry(
            {
                "id": str(uuid.uuid4()),
                "title": title,
                "content": content,
                "category": category or "",
                "tags": tags or [],
                "createdAt": created_at or now_iso,
                "updatedAt": updated_at or created_at or now_iso,
            }
        )
        with self._lock:
            payload = self._load_payload_unlocked()
            payload["users"].setdefault(normalized_user_id, []).append(entry)
            payload["users"][normalized_user_id] = self._sorted_entries(payload["users"][normalized_user_id])
            self._write_payload_unlocked(payload)
        return self._entry_with_aliases(entry)

    def get_entry(self, user_id: str, entry_id: str) -> Optional[Dict[str, Any]]:
        self._ensure_initialized()
        normalized_user_id = self._normalize_user_id(user_id)
        with self._lock:
            payload = self._load_payload_unlocked()
            for entry in payload["users"].get(normalized_user_id, []):
                if str(entry.get("id")) == str(entry_id):
                    return self._entry_with_aliases(entry)
        return None

    def update_entry(
        self,
        user_id: str,
        entry_id: str,
        title: Optional[str] = None,
        content: Optional[str] = None,
        tags: Optional[List[str]] = None,
        category: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        self._ensure_initialized()
        normalized_user_id = self._normalize_user_id(user_id)
        with self._lock:
            payload = self._load_payload_unlocked()
            entries = payload["users"].get(normalized_user_id, [])
            for index, raw_entry in enumerate(entries):
                if str(raw_entry.get("id")) != str(entry_id):
                    continue
                current = self._normalize_entry(raw_entry)
                current["title"] = title if title is not None else current["title"]
                current["content"] = content if content is not None else current["content"]
                current["category"] = category if category is not None else current["category"]
                if tags is not None:
                    current["tags"] = self._normalize_tags(tags)
                current["updatedAt"] = self._now_iso()
                entries[index] = current
                payload["users"][normalized_user_id] = self._sorted_entries(entries)
                self._write_payload_unlocked(payload)
                return self._entry_with_aliases(current)
        return None

    def delete_entry(self, user_id: str, entry_id: str) -> bool:
        self._ensure_initialized()
        normalized_user_id = self._normalize_user_id(user_id)
        with self._lock:
            payload = self._load_payload_unlocked()
            entries = payload["users"].get(normalized_user_id, [])
            next_entries = [entry for entry in entries if str(entry.get("id")) != str(entry_id)]
            if len(next_entries) == len(entries):
                return False
            payload["users"][normalized_user_id] = self._sorted_entries(next_entries)
            self._write_payload_unlocked(payload)
            return True

    def _build_search_keywords(self, query: str) -> List[str]:
        trimmed = query.strip()
        if not trimmed:
            return []
        keywords: List[str] = []
        if any("\u4e00" <= char <= "\u9fff" for char in trimmed):
            keywords.append(trimmed)
            if len(trimmed) >= 2:
                for idx in range(0, len(trimmed) - 1):
                    keyword = trimmed[idx : idx + 2]
                    if keyword != trimmed:
                        keywords.append(keyword)
            if len(trimmed) >= 3:
                for idx in range(0, len(trimmed) - 2):
                    keyword = trimmed[idx : idx + 3]
                    if keyword != trimmed:
                        keywords.append(keyword)
        else:
            keywords.extend(part for part in trimmed.split() if part)

        seen = set()
        out: List[str] = []
        for keyword in keywords:
            if len(keyword) < 1:
                continue
            lowered = keyword.lower()
            if lowered in seen:
                continue
            seen.add(lowered)
            out.append(keyword)
        return out

    def search_entries(self, user_id: str, keyword: str) -> List[Dict[str, Any]]:
        self._ensure_initialized()
        normalized_user_id = self._normalize_user_id(user_id)
        query = str(keyword or "").strip()
        if not query:
            return []

        keywords = self._build_search_keywords(query)
        query_lower = query.lower()
        entries = self.get_all_entries(normalized_user_id)
        scored_results = []

        for item in entries:
            title = (item.get("title") or "").lower()
            content = (item.get("content") or "").lower()
            category = (item.get("category") or "").lower()
            tags_text = " ".join(item.get("tags") or []).lower()
            full_text = " ".join(part for part in [title, content, category, tags_text] if part)

            score = 0
            title_matches = 0
            content_matches = 0

            for raw_keyword in keywords:
                keyword_lower = raw_keyword.lower()
                is_full_query = keyword_lower == query_lower
                is_two_char = len(keyword_lower) == 2 and keyword_lower != query_lower
                is_three_char = len(keyword_lower) == 3 and keyword_lower != query_lower

                if keyword_lower in title:
                    title_matches += 1
                    if is_full_query:
                        score += 150
                    elif is_two_char:
                        score += 100
                    elif is_three_char:
                        score += 80
                    else:
                        score += 60
                elif keyword_lower in content or keyword_lower in category or keyword_lower in tags_text:
                    content_matches += 1
                    if is_full_query:
                        score += 50
                    elif is_two_char:
                        score += 40
                    elif is_three_char:
                        score += 30
                    else:
                        score += 20

            if title_matches > 0:
                score += title_matches * 30
            if content_matches > 0:
                score += content_matches * 10
            if query_lower in full_text:
                score += 70

            if score >= 60:
                scored_results.append((score, item))

        scored_results.sort(
            key=lambda pair: (
                -pair[0],
                str(pair[1].get("updatedAt") or ""),
                str(pair[1].get("id") or ""),
            )
        )
        return [self._entry_with_aliases(item) for _, item in scored_results]

    def get_statistics(self, user_id: str) -> Dict[str, Any]:
        entries = self.get_all_entries(user_id)
        tag_count: Dict[str, int] = {}
        for entry in entries:
            for tag in entry.get("tags", []):
                tag_count[tag] = tag_count.get(tag, 0) + 1
        created_at = min((entry.get("createdAt") or "" for entry in entries), default="") or None
        last_updated = max((entry.get("updatedAt") or "" for entry in entries), default="") or None
        return {
            "total_entries": len(entries),
            "created_at": created_at,
            "last_updated": last_updated,
            "tag_statistics": tag_count,
        }

    def build_offline_reply(self, user_id: str, user_input: str) -> str:
        query = str(user_input or "").strip()
        if not query:
            return "（离线模式）请输入你想查询的内容。"

        results = self.search_entries(user_id, query)
        if results:
            top_items = results[:3]
            brief = "  ".join(
                f"{index}. {item.get('title') or '未命名'}："
                f"{((item.get('content') or '').replace(chr(10), ' ').replace(chr(13), ' ')).strip()[:80]}"
                f"{'…' if len((item.get('content') or '').strip()) > 80 else ''}"
                for index, item in enumerate(top_items, start=1)
            )
            return f"（离线模式：本地知识库命中 {len(results)} 条）  {brief}"

        normalized = query.lower()
        if normalized in GREETING_KEYWORDS:
            return "你好！当前为离线模式。我可以基于本地知识库帮你检索信息，或你也可以切换到在线模式获取更强的对话能力。"

        return "（离线模式）未在本地知识库中找到匹配内容。你可以先在“知识库”里新增条目，或切换到在线模式继续对话。"


_knowledge_base = None


def get_knowledge_base() -> KnowledgeBase:
    global _knowledge_base
    if _knowledge_base is None:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        _knowledge_base = KnowledgeBase(base_dir)
    return _knowledge_base


def get_knowledge_revision() -> int:
    return get_knowledge_base().get_revision()


def get_knowledge_file_path() -> str:
    return get_knowledge_base().get_file_path()


def get_all_knowledge_entries(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    return get_knowledge_base().get_all_entries(user_id or DEFAULT_USER_ID)


def add_knowledge_entry(
    user_id: Optional[str],
    title: str,
    content: str,
    tags: Optional[List[str]] = None,
    category: Optional[str] = None,
    created_at: Optional[str] = None,
    updated_at: Optional[str] = None,
) -> Dict[str, Any]:
    return get_knowledge_base().add_entry(
        user_id=user_id or DEFAULT_USER_ID,
        title=title,
        content=content,
        tags=tags,
        category=category,
        created_at=created_at,
        updated_at=updated_at,
    )


def get_knowledge_entry(entry_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    return get_knowledge_base().get_entry(user_id or DEFAULT_USER_ID, entry_id)


def update_knowledge_entry(
    entry_id: str,
    user_id: Optional[str] = None,
    title: Optional[str] = None,
    content: Optional[str] = None,
    tags: Optional[List[str]] = None,
    category: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    return get_knowledge_base().update_entry(user_id or DEFAULT_USER_ID, entry_id, title, content, tags, category)


def delete_knowledge_entry(entry_id: str, user_id: Optional[str] = None) -> bool:
    return get_knowledge_base().delete_entry(user_id or DEFAULT_USER_ID, entry_id)


def search_knowledge_entries(keyword: str, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    return get_knowledge_base().search_entries(user_id or DEFAULT_USER_ID, keyword)


def get_knowledge_statistics(user_id: Optional[str] = None) -> Dict[str, Any]:
    return get_knowledge_base().get_statistics(user_id or DEFAULT_USER_ID)


def generate_offline_knowledge_reply(user_id: Optional[str], user_input: str) -> str:
    return get_knowledge_base().build_offline_reply(user_id or DEFAULT_USER_ID, user_input)
