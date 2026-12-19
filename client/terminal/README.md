# Claw Harness Terminal

基于 Textual 的终端 UI。该工程独立于服务端，通过 HTTP 与 AG-UI SSE 连接 Claw Harness 服务端。

## 运行

```bash
cd client/terminal
uv sync
uv run claw-tui --server http://127.0.0.1:8000
```

也可直接执行 `uv run src/main.py`，命令行参数由 `src/main.py` 解析。

## 命令行参数

| 参数 | 环境变量 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `--server` | `CLAW_SERVER` | `http://127.0.0.1:8000` | 服务端地址 |
| `--model` | `CLAW_MODEL` | `gpt-4o-mini` | 输入框展示的模型名 |
| `--version` | - | - | 输出当前版本 |

## 快捷键

| 按键 | 行为 |
| --- | --- |
| `enter` | 发送输入内容；命令菜单打开时执行选中命令 |
| `/` | 在输入框打开斜杠命令菜单，支持 `/agents`、`/clear`、`/commands`、`/quit` |
| `↑` / `↓` | 在斜杠命令菜单中移动选中项 |
| `shift+tab` | 在 `Build` 与 `Plan` 模式间切换 |
| `ctrl+p` | 打开或关闭左侧命令侧栏 |
| `ctrl+n` | 开始新会话 |
| `ctrl+q` / `ctrl+c` | 退出 Claw Harness |
| `escape` | 关闭斜杠命令菜单；无菜单时取消当前运行 |

## 测试

```bash
cd client/terminal
uv run pytest
```
