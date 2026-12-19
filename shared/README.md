# shared

跨端协议目录，用于存放服务端与客户端共用的协议定义与测试数据。

```
shared/
├── README.md                        # 目录说明
├── contracts/                       # 跨端协议定义
│   ├── openapi.yaml                 # REST 接口
│   ├── events/
│   │   └── message.schema.json      # SSE / WebSocket 事件 schema
│   └── errors.json                  # 统一错误码
├── fixtures/                        # 测试共用的示例请求与响应
│   └── chat-stream.json
└── version                          # 协议版本号
```
