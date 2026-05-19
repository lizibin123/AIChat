# AIChat 🤖

> 终端 AI 助手 — 在命令行里和 AI 对话。支持 DeepSeek / OpenAI，流式输出，对话历史。

![Python](https://img.shields.io/badge/python-3.8%2B-green)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

---

## Features

- **多模型支持** — DeepSeek (deepseek-chat, deepseek-reasoner) 或 OpenAI (GPT-4o-mini)
- **流式输出** — 打字机效果，实时看到回复生成
- **对话历史** — 保存/加载/继续上一次对话
- **Rich UI** — 彩色 Markdown 渲染、面板、表格
- **纯终端** — 不需要浏览器，速度飞快

## Install & Run

```bash
# 安装依赖
pip3 install httpx rich

# 配置 API Key（首次运行会自动引导）
cd AIChat
python3 main.py --config

# 开始对话
python3 main.py

# 继续上一次对话
python3 main.py --resume
```

### 获取 API Key

**DeepSeek**（推荐，国内访问快）：
1. 打开 https://platform.deepseek.com
2. 注册 → 创建 API Key → 复制
3. 运行 `python3 main.py --config` 填入

## 命令

| 命令 | 作用 |
|---|---|
| `/help` | 显示帮助 |
| `/clear` | 清空当前对话 |
| `/save [名称]` | 保存对话 |
| `/list` | 列出已保存的对话 |
| `/load [名称]` | 加载对话 |
| `/model` | 切换模型 |
| `exit` | 退出 |

## Project structure

```
AIChat/
├── main.py            # 主程序（478 行）
├── requirements.txt   # httpx + rich
├── README.md
└── .env.example       # 配置模板
```

配置和数据存储在 `~/.aichat/` 下。

## Tech stack

| Component | Role |
|---|---|
| **Python 3** | Language |
| **httpx** | Streaming HTTP client (SSE) |
| **Rich** | Terminal UI (markdown, panels, tables) |
| **JSON** | Conversation persistence |

## License

MIT
