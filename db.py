import json
import os
import sqlite3

from flask import current_app, g

# 기본 용어 데이터 파일 경로
TERMS_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "terms.json")

# 테이블 생성 SQL (없을 때만 만든다)
SCHEMA = """
CREATE TABLE IF NOT EXISTS terms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    term TEXT NOT NULL,
    english TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL,
    meaning TEXT NOT NULL,
    explanation TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    category TEXT NOT NULL,
    total INTEGER NOT NULL,
    correct INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER NOT NULL REFERENCES attempts(id),
    term_id INTEGER NOT NULL,
    chosen_term_id INTEGER,
    is_correct INTEGER NOT NULL
);
"""


def get_db():
    """요청마다 DB 연결을 하나 만들어 g에 보관한다."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(e=None):
    """요청이 끝나면 DB 연결을 닫는다."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """테이블이 없으면 만들고, terms가 비어 있을 때만 기본 용어를 넣는다."""
    db = get_db()
    db.executescript(SCHEMA)

    count = db.execute("SELECT COUNT(*) FROM terms").fetchone()[0]
    if count == 0:
        with open(TERMS_JSON, encoding="utf-8") as f:
            terms = json.load(f)
        db.executemany(
            "INSERT INTO terms (term, english, category, meaning, explanation) VALUES (?, ?, ?, ?, ?)",
            [
                (t["term"], t.get("english", ""), t["category"], t["meaning"], t.get("explanation", ""))
                for t in terms
            ],
        )
    db.commit()


def init_app(app):
    """앱에 DB 정리 함수를 등록하고, 시작할 때 테이블과 기본 데이터를 준비한다."""
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
