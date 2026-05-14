import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from knowledge_base import KnowledgeBase


class _FakeCursor:
    def __init__(self, rows):
        self.rows = rows
        self.last_sql = ""

    def execute(self, sql):
        self.last_sql = sql

    def fetchone(self):
        if "SHOW TABLES LIKE 'knowledge_entries'" in self.last_sql:
            return {"table": "knowledge_entries"} if self.rows else None
        return None

    def fetchall(self):
        if "FROM knowledge_entries" in self.last_sql:
            return self.rows
        return []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class _FakeConnection:
    def __init__(self, rows):
        self.rows = rows

    def cursor(self):
        return _FakeCursor(self.rows)

    def close(self):
        return None


class KnowledgeBaseJsonTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.backend_dir = Path(self.temp_dir.name) / "backend"
        self.backend_dir.mkdir(parents=True, exist_ok=True)
        self.file_path = Path(self.temp_dir.name) / "knowledge.json"

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_base(self):
        return KnowledgeBase(str(self.backend_dir))

    def read_payload(self):
        return json.loads(self.file_path.read_text(encoding="utf-8"))

    def test_initializes_scaffold_file_when_missing(self):
        base = self.create_base()
        base._migrate_legacy_database_unlocked = lambda: False

        entries = base.get_all_entries("admin")

        self.assertTrue(self.file_path.exists())
        payload = self.read_payload()
        self.assertEqual(payload["schemaVersion"], 1)
        self.assertIn("users", payload)
        self.assertIsInstance(entries, list)

    def test_crud_isolated_by_user(self):
        base = self.create_base()
        base._migrate_legacy_database_unlocked = lambda: False
        base._write_payload_unlocked({"schemaVersion": 1, "users": {}})
        base._initialized = True

        alice_entry = base.add_entry("alice", "Alice title", "Alice content", tags=["alpha"], category="常用")
        bob_entry = base.add_entry("bob", "Bob title", "Bob content", tags=["beta"], category="售后")

        self.assertEqual(len(base.get_all_entries("alice")), 1)
        self.assertEqual(len(base.get_all_entries("bob")), 1)
        self.assertEqual(base.get_entry("alice", alice_entry["id"])["title"], "Alice title")
        self.assertIsNone(base.get_entry("alice", bob_entry["id"]))

        updated = base.update_entry("alice", alice_entry["id"], content="Updated content", tags=["alpha", "updated"])
        self.assertEqual(updated["content"], "Updated content")
        self.assertEqual(updated["tags"], ["alpha", "updated"])

        deleted = base.delete_entry("bob", bob_entry["id"])
        self.assertTrue(deleted)
        self.assertEqual(base.get_all_entries("bob"), [])

    def test_search_and_offline_reply_use_top_three_results(self):
        base = self.create_base()
        base._migrate_legacy_database_unlocked = lambda: False
        base._write_payload_unlocked({"schemaVersion": 1, "users": {}})
        base._initialized = True

        base.add_entry("tester", "网络排查手册", "标题命中应优先展示。", category="运维", tags=["网络", "排查"])
        base.add_entry("tester", "网络排查流程", "第二条标题命中。", category="运维", tags=["网络", "排查"])
        base.add_entry("tester", "网络排查案例", "第三条标题命中。", category="运维", tags=["网络", "排查"])
        base.add_entry("tester", "系统说明", "这条只有内容提到网络排查，所以应该排在标题命中结果之后。", category="运维", tags=["网络", "排查"])

        results = base.search_entries("tester", "网络排查")
        self.assertEqual(len(results), 4)
        self.assertEqual(
            {item["title"] for item in results[:3]},
            {"网络排查手册", "网络排查流程", "网络排查案例"},
        )

        reply = base.build_offline_reply("tester", "网络排查")
        self.assertIn("网络排查手册", reply)
        self.assertIn("网络排查流程", reply)
        self.assertIn("网络排查案例", reply)
        self.assertNotIn("系统说明", reply)

    def test_invalid_json_raises_value_error(self):
        self.file_path.write_text("{ invalid json", encoding="utf-8")
        base = self.create_base()

        with self.assertRaises(ValueError):
            base.get_all_entries("admin")

    def test_migrates_legacy_rows_once_when_file_missing(self):
        rows = [
            {
                "id": "legacy-1",
                "user_id": "u1",
                "title": "旧知识 1",
                "content": "旧内容 1",
                "category": "常用",
                "tags_json": json.dumps(["迁移"]),
                "created_at": "2026-04-14T10:00:00+08:00",
                "updated_at": "2026-04-14T10:00:00+08:00",
            },
            {
                "id": "legacy-2",
                "user_id": "u2",
                "title": "旧知识 2",
                "content": "旧内容 2",
                "category": "售后",
                "tags_json": json.dumps(["迁移", "测试"]),
                "created_at": "2026-04-14T11:00:00+08:00",
                "updated_at": "2026-04-14T11:00:00+08:00",
            },
        ]
        base = self.create_base()
        base._get_legacy_connection = lambda: _FakeConnection(rows)

        entries_u1 = base.get_all_entries("u1")
        entries_u2 = base.get_all_entries("u2")

        self.assertEqual(len(entries_u1), 1)
        self.assertEqual(entries_u1[0]["id"], "legacy-1")
        self.assertEqual(len(entries_u2), 1)
        self.assertEqual(entries_u2[0]["tags"], ["迁移", "测试"])
        self.assertTrue(self.file_path.exists())


if __name__ == "__main__":
    unittest.main()
