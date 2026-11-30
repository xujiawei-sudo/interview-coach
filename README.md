# interview-coach

> 面试模拟 Agent：贴一段岗位 JD，AI 出题、按维度打分、连续追问，最后生成复盘报告。

**在线体验**：<https://interview-coach-357480-13-1432626057.sh.run.tcloudbase.com>

![首页](docs/images/home.png)

![评分结果](docs/images/score.png)

## 功能

- 流式出题：按 JD 生成面试题，逐字输出（SSE）
- 四维评分：技术准确性 / 思考深度 / 表达清晰度 / 项目经验
- 多轮追问：根据回答继续追问，带上下文评分
- 复盘报告：轮次、平均分、进步值、各维度趋势
- AI 教练点评：针对整场表现给出改进建议

## 技术栈

- Python 3.11+（部署镜像使用 3.12）
- FastAPI · Uvicorn
- DeepSeek API（`deepseek-chat`）
- SQLite（`sessions` / `rounds` 两张表）
- 原生 HTML / JavaScript（`EventSource` 接收流式响应）
- Docker + 腾讯云 CloudBase 云托管（部署）

## 本地运行

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置 API Key（PowerShell）
$env:DEEPSEEK_API_KEY="sk-xxxx"

# 3. 启动
uvicorn app.main:app --reload
```

打开 <http://127.0.0.1:8000/> 使用页面，<http://127.0.0.1:8000/docs> 查看接口文档。

## 目录结构

```
interview-coach/
├── app/
│   ├── main.py            # 路由与接口
│   ├── agent/
│   │   ├── tools.py       # 调用大模型
│   │   ├── scoring.py     # 评分与教练点评
│   │   └── store.py       # SQLite 持久化
│   └── static/index.html  # 前端页面
├── data/                  # SQLite 数据（不入库）
├── Dockerfile             # 云端构建
└── requirements.txt
```

## 接口

| 方法   | 路径                       | 说明          |
| ---- | ------------------------ | ----------- |
| GET  | `/`                      | 页面          |
| GET  | `/generate-question?jd=` | 流式生成题目（SSE） |
| POST | `/score-answer`          | 单轮 / 多轮评分   |
| POST | `/sessions`              | 创建会话        |
| GET  | `/sessions/{id}/report`  | 复盘报告        |
| POST | `/sessions/{id}/summary` | AI 教练点评     |

## 已知限制

云端容器的磁盘是临时的，重新部署后 SQLite 中的历史会话会清空。后续可挂载云硬盘或改用 PostgreSQL。
