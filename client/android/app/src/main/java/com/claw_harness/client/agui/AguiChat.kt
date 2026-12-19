package com.claw_harness.client.agui

import com.agui.client.agent.AbstractAgent
import com.agui.client.agent.HttpAgent
import com.agui.client.agent.HttpAgentConfig
import com.agui.core.types.Message
import com.agui.core.types.SystemMessage
import dev.ynagai.agui.agent.AgentSession
import kotlinx.serialization.json.JsonObject
import kotlin.uuid.ExperimentalUuidApi
import kotlin.uuid.Uuid

/**
 * 连接云端 AG-UI agent 的必要参数。
 *
 * @param url 云端 agent 的 AG-UI 端点（POST + SSE）。
 * @param threadId 会话 id。同一会话的请求都带它；历史存在云端 SQLite，客户端不持久化。
 * @param bearerToken 鉴权 token，以 `Authorization: Bearer <token>` 头发送。
 * @param systemPrompt 人设/系统提示词。作为首条 SystemMessage 随请求发出。
 */
data class AguiConnection(
    val url: String,
    val threadId: String,
    val bearerToken: String? = null,
    val systemPrompt: String? = null,
)

/**
 * 建一个连到云端 agent 的 [AgentSession]。
 *
 * 客户端只做 AG-UI 事件渲染：不跑 agent 循环、不直接读写数据库。
 * 事件流由 [AgentSession] 折叠成 `StateFlow<UiTranscript>`，界面直接 collect 渲染。
 */
fun createAguiSession(
    connection: AguiConnection,
    onWarning: (String) -> Unit = {},
): AgentSession = AgentSession(
    agent = createHttpAgent(connection),
    onWarning = onWarning,
)

/**
 * 建一个走 HTTP/SSE 的 AG-UI agent。
 *
 * 鉴权放在 `HttpAgentConfig.headers` 里而不是每个请求上：`AbstractAgent` 的 run 路径
 * 没有单独改头的地方。
 */
fun createHttpAgent(connection: AguiConnection): AbstractAgent = HttpAgent(
    config = HttpAgentConfig(
        url = connection.url,
        // 一个 AgentSession 就是一个线程，threadId 由 AbstractAgent 持有。
        threadId = connection.threadId,
        initialMessages = buildInitialMessages(connection.systemPrompt),
        headers = buildMap {
            connection.bearerToken
                ?.takeIf { it.isNotBlank() }
                ?.let { put("Authorization", "Bearer $it") }
        },
        initialState = JsonObject(emptyMap()),
    ),
    httpClient = null,
)

/** `systemPrompt` 作为首条 SystemMessage 放进初始消息列表。 */
@OptIn(ExperimentalUuidApi::class)
private fun buildInitialMessages(systemPrompt: String?): List<Message> =
    systemPrompt
        ?.takeIf { it.isNotBlank() }
        ?.let { listOf(SystemMessage(id = Uuid.random().toString(), content = it)) }
        .orEmpty()
