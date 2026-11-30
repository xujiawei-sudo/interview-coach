from fastapi.responses import FileResponse
import json
import os
import time
from fastapi.staticfiles import StaticFiles
import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from app.agent.scoring import score_answer, summarize
from app.agent.tools import add, avg, safe_div, fetch_repo_count
from pydantic import BaseModel

from app.agent.scoring import score_answer
from app.agent.store import (build_report, create_session, get_rounds,
                             get_session, init_db, save_round)

app = FastAPI(title="Interview Coach")
init_db()
@app.get("/")
def index():
    return FileResponse("app/static/index.html")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/calc")
def calc(a: int, b: int):
    return {"a": a, "b": b, "add": add(a, b), "avg": avg([a, b])}

@app.get("/question/{qid}")
def get_question(qid: int):
    return {"id": qid, "text": "请介绍一下你最有代表性的项目"}

@app.get("/div")
def div(a: int, b: int):
    result = safe_div(a, b)
    if result is None:
        return {"error": "除数不能为 0"}
    return {"result": result}

@app.get("/score")
def score(answer: str):
    if not answer.strip():
        raise HTTPException(status_code=400, detail="答案不能为空")
    return {"length": len(answer)}

@app.get("/github/{username}")
def github(username: str):
    return {"repos": fetch_repo_count(username)}

@app.get("/stream-demo")
def stream_demo():
    def generate():
        for i in range(5):
            yield f"data: 第{i+1}段\n\n"
            time.sleep(0.5)

    return StreamingResponse(generate(), media_type="text/event-stream")

@app.get("/generate-question")
def generate_question(jd: str):
    def generate():
        try:
            r = requests.post(
                "https://api.deepseek.com/chat/completions",
                headers={
                    "Authorization": f"Bearer {os.getenv('DEEPSEEK_API_KEY')}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "deepseek-chat",
                    "messages": [
                        {
                            "role": "system",
                            "content": "你是技术面试官。根据岗位 JD 出一道面试题，只输出题目本身，不要解释。",
                        },
                        {"role": "user", "content": jd},
                    ],
                    "stream": True,
                },
                stream=True,
                timeout=60,
            )
            r.raise_for_status()

            for line in r.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data: "):
                    continue
                payload = line[6:]
                if payload == "[DONE]":
                    break
                chunk = json.loads(payload)
                delta = chunk["choices"][0]["delta"].get("content", "")
                if delta:
                    yield f"data: {delta}\n\n"

        except Exception as e:
            yield f"data: [错误] {e}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
class ScoreRequest(BaseModel):
    jd: str
    question: str
    answer: str
    history: list = []
    session_id: int | None = None      # ← 新增

@app.post("/score-answer")
def score_answer_api(req: ScoreRequest):
    if not req.answer.strip():
        raise HTTPException(status_code=400, detail="回答不能为空")

    try:
        result = score_answer(req.jd, req.question, req.answer, req.history)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"评分失败：{e}")

    # 评分成功后才存，失败不写脏数据
    if req.session_id is not None:
        if get_session(req.session_id) is None:
            raise HTTPException(status_code=404, detail="会话不存在，请先创建会话")
        round_no = len(get_rounds(req.session_id)) + 1
        save_round(req.session_id, round_no, req.answer, result)

    return result
class SessionRequest(BaseModel):
    jd: str
    question: str

@app.post("/sessions")
def create_session_api(req: SessionRequest):
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="题目不能为空")
    return {"session_id": create_session(req.jd, req.question)}

@app.get("/sessions/{session_id}/report")
def report_api(session_id: int):
    report = build_report(session_id)
    if report is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return report
@app.post("/sessions/{session_id}/summary")
def summary_api(session_id: int):
    report = build_report(session_id)
    if report is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if not report["summary"]:
        raise HTTPException(status_code=400, detail="还没有评分记录")

    try:
        text = summarize(report["session"], report["summary"])
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"生成点评失败：{e}")

    return {"ai_summary": text}