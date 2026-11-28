import json
import os
import re

import requests

SYSTEM_PROMPT = """你是一名资深技术面试官，正在评估候选人对面试题的回答。

请严格按以下 JSON 格式输出，不要输出任何其他文字、不要用 markdown 代码块包裹：

{
  "total": 总分（0-10 的数字，保留一位小数）,
  "dimensions": [
    {"name": "技术准确性", "score": 0-10 的整数, "comment": "一句话点评"},
    {"name": "思考深度", "score": 0-10 的整数, "comment": "一句话点评"},
    {"name": "表达清晰度", "score": 0-10 的整数, "comment": "一句话点评"},
    {"name": "项目经验", "score": 0-10 的整数, "comment": "一句话点评"}
  ],
  "strengths": ["亮点1", "亮点2"],
  "improvements": ["具体可执行的改进建议1", "具体可执行的改进建议2"],
  "follow_up": "基于这个回答的追问（一句话）"
}

评分标准：
- 0-3 分：明显错误或答非所问
- 4-6 分：基本正确但不完整
- 7-8 分：正确且有条理
- 9-10 分：准确、深入、有实战细节
如果输入中包含【此前对话】，说明这是多轮追问场景。
此时评分要针对【本轮候选人回答】对最后一次追问的应答质量，
不要重新按原始面试题逐条检查完整性，也不要因为回答没覆盖原始题目的其他要求而扣分。
"""

def _extract_json(text):
    """从模型输出里抠出 JSON，容忍代码块包裹和前后多余文字。"""
    text = text.strip()

    matched = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if matched:
        text = matched.group(1).strip()

    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1:
        text = text[start : end + 1]

    return json.loads(text)

def score_answer(jd, question, answer, history=None):
    lines = [
        f"岗位 JD：{jd}",
        "",
        f"原始面试题：{question}",
    ]

    if history:
        lines.append("")
        lines.append("【此前对话】")
        for item in history:
            who = "面试官追问" if item.get("role") == "assistant" else "候选人回答"
            lines.append(f"{who}：{item.get('content', '')}")

    lines.append("")
    lines.append(f"【本轮候选人回答】{answer}")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(lines)},
    ]
    r = requests.post(
        "https://api.deepseek.com/chat/completions",
        headers={
            "Authorization": f"Bearer {os.getenv('DEEPSEEK_API_KEY')}",
            "Content-Type": "application/json",
        },
        json={
            "model": "deepseek-chat",
            "messages": messages,
            "temperature": 0.3,
            "response_format": {"type": "json_object"},
        },
        timeout=60,
    )
    r.raise_for_status()

    content = r.json()["choices"][0]["message"]["content"]
    return _extract_json(content)