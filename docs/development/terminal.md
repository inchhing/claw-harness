# 终端 UI

终端 UI 位于 `client/terminal/`，使用 Textual 实现，作为独立 uv 工程运行。

## 依赖安装

```bash
cd client/terminal
uv sync
```

## 启动

```bash
uv run claw-tui --server http://127.0.0.1:8000 --model gpt-4o-mini
```

服务端需先按 [server.md](./server.md) 启动。

## 测试

```bash
cd client/terminal
uv run pytest
```
