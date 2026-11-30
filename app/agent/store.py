import json
import os
import sqlite3
from datetime import datetime

DB_PATH = "data/interview.db"
os.makedirs("data", exist_ok=True)   # 新增：目录不存在就创建，已存在也不报错
CREATE_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    jd          TEXT NOT NULL,
    question    TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rounds (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id    INTEGER NOT NULL,
    round_no      INTEGER NOT NULL,
    answer        TEXT NOT NULL,
    total         REAL NOT NULL,
    dimensions    TEXT NOT NULL,
    strengths     TEXT NOT NULL,
    improvements  TEXT NOT NULL,
    follow_up     TEXT,
    created_at    TEXT NOT NULL
);
"""

def _conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def init_db():
    conn = _conn()
    try:
        conn.executescript(CREATE_SQL)
        conn.commit()
    finally:
        conn.close()

def create_session(jd, question):
    conn = _conn()
    try:
        cur = conn.execute(
            "INSERT INTO sessions (jd, question, created_at) VALUES (?, ?, ?)",
            (jd, question, _now()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()

def save_round(session_id, round_no, answer, result):
    conn = _conn()
    try:
        conn.execute(
            """INSERT INTO rounds
               (session_id, round_no, answer, total, dimensions,
                strengths, improvements, follow_up, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                session_id,
                round_no,
                answer,
                result["total"],
                json.dumps(result["dimensions"], ensure_ascii=False),
                json.dumps(result["strengths"], ensure_ascii=False),
                json.dumps(result["improvements"], ensure_ascii=False),
                result.get("follow_up", ""),
                _now(),
            ),
        )
        conn.commit()
    finally:
        conn.close()

def get_session(session_id):
    conn = _conn()
    try:
        row = conn.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def get_rounds(session_id):
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT * FROM rounds WHERE session_id = ? ORDER BY round_no",
            (session_id,),
        ).fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item["dimensions"] = json.loads(item["dimensions"])
            item["strengths"] = json.loads(item["strengths"])
            item["improvements"] = json.loads(item["improvements"])
            out.append(item)
        return out
    finally:
        conn.close()

def build_report(session_id):
    session = get_session(session_id)
    if not session:
        return None

    rounds = get_rounds(session_id)
    if not rounds:
        return {"session": session, "rounds": [], "summary": None}

    totals = [r["total"] for r in rounds]

    dim_scores = {}
    for r in rounds:
        for d in r["dimensions"]:
            dim_scores.setdefault(d["name"], []).append(d["score"])

    dimensions = [
        {"name": name, "avg": round(sum(v) / len(v), 1), "trend": v}
        for name, v in dim_scores.items()
    ]

    weakest = min(dimensions, key=lambda d: d["avg"])

    return {
        "session": session,
        "rounds": rounds,
        "summary": {
            "round_count": len(rounds),
            "avg_total": round(sum(totals) / len(totals), 1),
            "best": max(totals),
            "worst": min(totals),
            "first": totals[0],
            "last": totals[-1],
            "delta": round(totals[-1] - totals[0], 1),
            "dimensions": dimensions,
            "weakest": weakest,
        },
    }

if __name__ == "__main__":
    init_db()
    sid = create_session("Python后端，熟悉FastAPI", "自测：说说缓存穿透怎么解")
    save_round(
        sid, 1, "自测回答 1",
        {
            "total": 7.5,
            "dimensions": [
                {"name": "技术准确性", "score": 8, "comment": "自测"},
                {"name": "思考深度", "score": 7, "comment": "自测"},
            ],
            "strengths": ["自测亮点"],
            "improvements": ["自测建议"],
            "follow_up": "自测追问",
        },
    )
    save_round(
        sid, 2, "自测回答 2",
        {
            "total": 8.5,
            "dimensions": [
                {"name": "技术准确性", "score": 9, "comment": "自测"},
                {"name": "思考深度", "score": 8, "comment": "自测"},
            ],
            "strengths": ["自测亮点 2"],
            "improvements": ["自测建议 2"],
            "follow_up": "自测追问 2",
        },
    )
    print(json.dumps(build_report(sid), ensure_ascii=False, indent=2))