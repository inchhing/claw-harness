# Claw Harness - Light Personal Agent

> 当先版本的 Claw Harness 没有提供第三方聊天平台接口，仅提供适配 Android 系统的软件
> Claw Harness 设计上仅支持单人使用，当前版本没有多用户管理机制

## 如何使用

 - 在 Release 中下载 Android 客户端
 - 在云服务器中部署 Claw Harness 服务端

## 项目概览

项目由 Android 客户端、终端 UI、Python 服务端以及两端共用的协议目录组成，完整文档见 [docs/README.md](docs/README.md)。

```
claw-harness/
├── client/
│   ├── android/
│   └── terminal/
├── server/
├── shared/
└── docs/
```

- `client/`：客户端工程。Android 客户端位于 `client/android/`，终端 UI 位于 `client/terminal/`，详见 [client/terminal/README.md](client/terminal/README.md)。
- `server/`：Python 服务端，详见 [server/README.md](server/README.md)。
- `shared/`：跨端协议定义与测试数据，详见 [shared/README.md](shared/README.md)。
- `docs/`：架构、开发、部署与架构决策记录，详见 [docs/README.md](docs/README.md)。