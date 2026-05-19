#!/usr/bin/env python3
"""
AIChat 🤖 — 终端 AI 助手 (Terminal AI Assistant).

Interactive CLI chat client for DeepSeek and OpenAI APIs.
Streaming responses, conversation history, Rich terminal UI.
"""

import os
import json
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import httpx
except ImportError:
    print("请先安装依赖:  pip3 install httpx rich")
    sys.exit(1)

try:
    from rich.console import Console
    from rich.markdown import Markdown
    from rich.panel import Panel
    from rich.prompt import Prompt
    from rich.table import Table
    from rich.text import Text
    from rich import box
except ImportError:
    print("请先安装依赖:  pip3 install httpx rich")
    sys.exit(1)


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

APP_DIR = Path.home() / ".aichat"
APP_DIR.mkdir(exist_ok=True)
ENV_FILE = APP_DIR / ".env"
HISTORY_DIR = APP_DIR / "conversations"
HISTORY_DIR.mkdir(exist_ok=True)
CURRENT_SESSION = APP_DIR / "current.json"

DEFAULT_SYSTEM_PROMPT = "You are a helpful assistant. Be concise and practical."

# Load .env
def load_env():
    """Load configuration from .env file."""
    config = {
        "DEEPSEEK_API_KEY": os.environ.get("DEEPSEEK_API_KEY", ""),
        "OPENAI_API_KEY": os.environ.get("OPENAI_API_KEY", ""),
        "AI_PROVIDER": os.environ.get("AI_PROVIDER", "deepseek"),
    }
    env_file = ENV_FILE if ENV_FILE.exists() else None
    if env_file:
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, val = line.partition("=")
                key = key.strip()
                val = val.strip().strip("\"'")
                # Don't override env vars already set
                if key not in os.environ:
                    config[key] = val
    return config

config = load_env()
console = Console()


# ---------------------------------------------------------------------------
# API Client
# ---------------------------------------------------------------------------

def get_api_config():
    """Return (provider, api_key, base_url, model) based on config."""
    provider = config.get("AI_PROVIDER", "deepseek")
    if provider == "deepseek":
        return (
            "deepseek",
            config.get("DEEPSEEK_API_KEY", ""),
            "https://api.deepseek.com",
            "deepseek-chat",
        )
    elif provider == "openai":
        return (
            "openai",
            config.get("OPENAI_API_KEY", ""),
            "https://api.openai.com/v1",
            "gpt-4o-mini",
        )
    return None, None, None, None


def chat_stream(messages, model=None):
    """Send chat request and yield response chunks as they arrive."""
    provider, api_key, base_url, default_model = get_api_config()
    if not api_key:
        console.print("[red]❌ 未配置 API Key[/red]")
        console.print("请运行:  [bold]python3 main.py --config[/bold]")
        return

    model = model or default_model
    url = f"{base_url}/chat/completions"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "max_tokens": 4096,
    }

    try:
        with httpx.Client(timeout=120) as client:
            with client.stream("POST", url, json=payload, headers=headers) as resp:
                if resp.status_code != 200:
                    error_body = resp.read().decode()
                    console.print(f"[red]API 错误 ({resp.status_code}): {error_body}[/red]")
                    return
                for line in resp.iter_lines():
                    if not line:
                        continue
                    if line.startswith("data: "):
                        data = line[6:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data)
                            delta = chunk.get("choices", [{}])[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                yield content
                        except json.JSONDecodeError:
                            continue
    except httpx.ConnectError:
        console.print("[red]❌ 网络连接失败，请检查网络或代理设置[/red]")
    except httpx.TimeoutException:
        console.print("[red]❌ 请求超时，请重试[/red]")
    except Exception as e:
        console.print(f"[red]❌ 请求失败: {e}[/red]")


# ---------------------------------------------------------------------------
# Conversation persistence
# ---------------------------------------------------------------------------

def load_conversation(path):
    """Load a conversation from JSON file."""
    try:
        with open(path) as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return {"title": "New Chat", "messages": [], "model": "deepseek-chat"}


def save_conversation(path, data):
    """Save a conversation to JSON file."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def list_conversations():
    """List all saved conversations sorted by date (newest first)."""
    files = []
    for f in HISTORY_DIR.iterdir():
        if f.suffix == ".json" and f.name != "current.json":
            try:
                data = load_conversation(f)
                msg_count = len(data.get("messages", [])) // 2
                mtime = datetime.fromtimestamp(f.stat().st_mtime)
                files.append((f.stem, data.get("title", "Untitled"), msg_count, mtime))
            except Exception:
                continue
    files.sort(key=lambda x: x[3], reverse=True)
    return files


# ---------------------------------------------------------------------------
# UI - Display helpers
# ---------------------------------------------------------------------------

WELCOME = """
[bold blue]AIChat 🤖[/bold blue]  —  终端 AI 助手

输入 [bold]exit[/bold] 退出  |  输入 [bold]/help[/bold] 查看命令
"""

HELP_TEXT = """
[bold]命令:[/bold]

  [bold]/help[/bold]          显示此帮助
  [bold]/clear[/bold]        清空当前对话
  [bold]/save[/bold]         保存当前对话
  [bold]/save [name][/bold]  保存为指定名称
  [bold]/list[/bold]         列出已保存的对话
  [bold]/load [name][/bold]  加载保存的对话
  [bold]/model[/bold]        切换模型
  [bold]exit[/bold]          退出
"""


def print_saved_table():
    """Print saved conversations as a table."""
    convos = list_conversations()
    if not convos:
        console.print("[dim]还没有保存的对话[/dim]")
        return
    table = Table(box=box.ROUNDED)
    table.add_column("名称", style="cyan")
    table.add_column("标题", style="yellow", max_width=40)
    table.add_column("消息", justify="right")
    table.add_column("时间", style="dim", max_width=20)
    for name, title, count, mtime in convos:
        table.add_row(name, title, str(count), mtime.strftime("%m-%d %H:%M"))
    console.print(table)


def print_message(role, content, first=False):
    """Print a formatted message."""
    if role == "system":
        return
    prefix = "🧑 You" if role == "user" else "🤖 AI"
    style = "green" if role == "user" else "blue"
    md = Markdown(content.strip())
    panel = Panel(md, title=f"[bold {style}]{prefix}[/bold {style}]",
                  border_style=style,
                  box=box.ROUNDED)
    console.print(panel)


# ---------------------------------------------------------------------------
# Main chat loop
# ---------------------------------------------------------------------------

def chat_loop(session, resume=False):
    """Main interactive chat loop."""
    messages = session.get("messages", [])
    model = session.get("model", "deepseek-chat")

    if not resume or not messages:
        # Add system prompt if not present
        if not messages or messages[0].get("role") != "system":
            messages.insert(0, {"role": "system", "content": DEFAULT_SYSTEM_PROMPT})
        console.print(WELCOME)

    # Show existing messages if resuming
    if resume and len(messages) > 1:
        for msg in messages[1:]:
            print_message(msg["role"], msg["content"])

    while True:
        try:
            user_input = Prompt.ask("\n[bold green]You[/bold green]")
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]再见！[/dim]")
            break

        # -- Commands --
        if user_input.lower() == "exit":
            console.print("[dim]再见！[/dim]")
            break

        if user_input.startswith("/"):
            cmd = user_input[1:].strip().lower()
            parts = cmd.split(maxsplit=1)
            cmd_name = parts[0] if parts else ""
            cmd_arg = parts[1] if len(parts) > 1 else ""

            if cmd_name == "help":
                console.print(HELP_TEXT)

            elif cmd_name == "clear":
                messages = []
                messages.insert(0, {"role": "system", "content": DEFAULT_SYSTEM_PROMPT})
                console.print("[dim]对话已清空[/dim]")

            elif cmd_name == "save":
                name = cmd_arg or datetime.now().strftime("chat_%Y%m%d_%H%M%S")
                # Generate title from first user message
                title_text = "Untitled"
                for m in messages[1:]:
                    if m["role"] == "user":
                        title_text = m["content"][:40] + ("…" if len(m["content"]) > 40 else "")
                        break
                save_data = {
                    "title": title_text,
                    "messages": messages,
                    "model": model,
                    "saved_at": datetime.now().isoformat(),
                }
                save_path = HISTORY_DIR / f"{name}.json"
                save_conversation(save_path, save_data)
                # Also save a copy as current.json
                save_conversation(CURRENT_SESSION, save_data)
                console.print(f"[green]✅ 已保存: [bold]{name}[/bold][/green]")

            elif cmd_name == "list":
                print_saved_table()

            elif cmd_name == "load":
                if not cmd_arg:
                    console.print("[yellow]用法: /load <名称>[/yellow]")
                    print_saved_table()
                    continue
                load_path = HISTORY_DIR / f"{cmd_arg}.json"
                if not load_path.exists():
                    console.print(f"[red]未找到对话: {cmd_arg}[/red]")
                    continue
                data = load_conversation(load_path)
                messages = data.get("messages", [])
                model = data.get("model", model)
                console.print(f"[green]✅ 已加载: [bold]{cmd_arg}[/bold][/green]")

            elif cmd_name == "model":
                provider = config.get("AI_PROVIDER", "deepseek")
                if provider == "deepseek":
                    model_options = ["deepseek-chat", "deepseek-reasoner"]
                else:
                    model_options = ["gpt-4o-mini", "gpt-4o", "gpt-3.5-turbo"]
                console.print("[bold]可用模型:[/bold]")
                for m in model_options:
                    marker = " ●" if m == model else ""
                    console.print(f"  {m}{marker}")
                new_model = Prompt.ask("输入模型名称", default=model)
                if new_model in model_options:
                    model = new_model
                    console.print(f"[green]✅ 已切换: {model}[/green]")
                else:
                    console.print(f"[yellow]未知模型，仍使用: {model}[/yellow]")

            else:
                console.print(f"[yellow]未知命令: {cmd_name}  (/help 查看帮助)[/yellow]")

            continue

        # -- Normal chat --
        if not user_input.strip():
            continue

        # Add user message
        messages.append({"role": "user", "content": user_input})
        print_message("user", user_input)

        # Get AI response
        full_response = ""
        with console.status("[dim]思考中…[/dim]", spinner="dots"):
            for chunk in chat_stream(messages, model):
                full_response += chunk

        if full_response:
            messages.append({"role": "assistant", "content": full_response})
            print_message("assistant", full_response)

            # Auto-save current state
            title_text = "Current Chat"
            for m in messages[1:]:
                if m["role"] == "user":
                    title_text = m["content"][:40] + ("…" if len(m["content"]) > 40 else "")
                    break
            save_conversation(CURRENT_SESSION, {
                "title": title_text,
                "messages": messages,
                "model": model,
                "saved_at": datetime.now().isoformat(),
            })


# ---------------------------------------------------------------------------
# Config wizard
# ---------------------------------------------------------------------------

def config_wizard():
    """Interactive configuration setup."""
    console.print(Panel.fit("[bold]AIChat 配置向导[/bold]", style="blue"))

    # DeepSeek Key
    current_ds = config.get("DEEPSEEK_API_KEY", "")
    masked = current_ds[:6] + "****" + current_ds[-4:] if len(current_ds) > 12 else ""
    console.print(f"当前 DeepSeek Key: [bold]{masked or '(未设置)'}[/bold]")
    ds_key = Prompt.ask(
        "输入 DeepSeek API Key（留空不变，获取: https://platform.deepseek.com）",
        default="",
    )
    if ds_key:
        config["DEEPSEEK_API_KEY"] = ds_key

    # OpenAI Key (optional)
    current_oa = config.get("OPENAI_API_KEY", "")
    if current_oa:
        masked = current_oa[:6] + "****" + current_oa[-4:] if len(current_oa) > 12 else ""
        console.print(f"当前 OpenAI Key: [bold]{masked}[/bold]")
    oa_key = Prompt.ask(
        "输入 OpenAI API Key（可选，留空跳过）",
        default="",
    )
    if oa_key:
        config["OPENAI_API_KEY"] = oa_key

    # Provider
    current_provider = config.get("AI_PROVIDER", "deepseek")
    provider = Prompt.ask(
        "默认 Provider",
        choices=["deepseek", "openai"],
        default=current_provider,
    )
    config["AI_PROVIDER"] = provider

    # Save
    with open(ENV_FILE, "w") as f:
        f.write(f"# AIChat config — generated {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"DEEPSEEK_API_KEY={config.get('DEEPSEEK_API_KEY', '')}\n")
        f.write(f"OPENAI_API_KEY={config.get('OPENAI_API_KEY', '')}\n")
        f.write(f"AI_PROVIDER={config.get('AI_PROVIDER', 'deepseek')}\n")

    console.print(f"\n[green]✅ 配置已保存到 {ENV_FILE}[/green]")


# ---------------------------------------------------------------------------
# CLI entry
# ---------------------------------------------------------------------------

def print_banner():
    console.print(r"""
[bold blue]    ╔═══════════════════════════╗
    ║     AIChat 🤖              ║
    ║     Terminal AI Assistant   ║
    ╚═══════════════════════════╝[/bold blue]
    """)


def main():
    if "--config" in sys.argv:
        config_wizard()
        return

    if "--history" in sys.argv:
        print_saved_table()
        return

    # Check if API key is configured
    provider, api_key, _, _ = get_api_config()
    if not api_key:
        console.print("[yellow]⚠️  尚未配置 API Key[/yellow]")
        if Confirm.ask("现在配置？", default=True):
            config_wizard()
            provider, api_key, _, _ = get_api_config()
            if not api_key:
                console.print("[red]配置后仍需填入 API Key 才能使用[/red]")
                return
        else:
            console.print("请运行:  [bold]python3 main.py --config[/bold]")
            return

    # Load session
    if "--resume" in sys.argv and CURRENT_SESSION.exists():
        session = load_conversation(CURRENT_SESSION)
        console.print(f"[dim]继续上一次对话[/dim]")
        chat_loop(session, resume=True)
    else:
        session = {"messages": [], "model": "deepseek-chat"}
        print_banner()
        chat_loop(session)


if __name__ == "__main__":
    try:
        from rich.prompt import Confirm
        main()
    except KeyboardInterrupt:
        console.print("\n[dim]再见！[/dim]")
