package com.claw_harness.client.chat

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/**
 * 聊天域模型。纯数据 —— 不依赖网络、不依赖 AG-UI，界面与传输解耦。
 *
 * 流式输出期间，助手消息的 [ChatMessage.text] 会被持续追加。
 * UI 的渲染与「是否追尾」的判断都以这些模型为准。
 */
data class ChatMessage(
    val id: String,
    val role: Role,
    val text: String,
    /** 流式输出中（助手消息）。决定是否显示光标与是否还在增长。 */
    val streaming: Boolean = false,
    /** 用户消息被编辑时的草稿；null 表示未在编辑。 */
    val editing: String? = null,
) {
    enum class Role { USER, ASSISTANT }
}

/** 模型选项：名 + 一句白话说明。 */
data class ModelOption(
    val id: String,
    val name: String,
    val blurb: String,
)

/** 响应强度 / 努力程度。对应 Low / High / Max 逻辑，但用用户能读懂的中文。 */
enum class Effort(val label: String, val description: String) {
    CONCISE("简洁", "字数少，直奔重点"),
    BALANCED("均衡", "常规篇幅与深度"),
    THOROUGH("详尽", "展开论证，细节更多"),
    ;

    /** 芯片上显示的小标签（英文，对应设计稿的 Low/High/Max 感）。 */
    val shortLabel: String
        get() = when (this) {
            CONCISE -> "Low"
            BALANCED -> "High"
            THOROUGH -> "Max"
        }
}

/**
 * 会话级能力开关。它们和附件一起放在「+」面板里：
 * 一次点击就完成「给 AI 什么」与「AI 能用什么」的决策。
 */
data class TalkCapabilities(
    val webSearch: Boolean = false,
)

/** 顶栏的隐私语义：不保存此对话。 */
data class PrivacyState(
    val incognito: Boolean = false,
)

/** 一次完整的会话状态。 */
data class ChatSessionState(
    val sidebarOpen: Boolean = false,
    val model: ModelOption,
    val effort: Effort = Effort.BALANCED,
    val capabilities: TalkCapabilities = TalkCapabilities(),
    val privacy: PrivacyState = PrivacyState(),
    val history: List<ChatSessionSummary> = emptyList(),
) {
    /** 当前会话 id —— 用于「新对话」后重建。 */
    val currentConversationId: String? = null
}

/** 侧边栏里的会话摘要。 */
data class ChatSessionSummary(
    val id: String,
    val title: String,
    val updatedLabel: String,
)

// ─────────────────────────────────────────────────────────────────────────────
// 假实现：一个可交互的内存会话模型，供预览与本地跑通 UI。

/**
 * 内存版聊天会话：**只**用本地生成的响应模拟流式输出。
 * 它替代真实传输层时，UI 的渲染/滚动/输入可用性等行为与线上一致。
 */
class FakeChatState(initialMessages: List<ChatMessage> = emptyList()) {
    // Compose state：写这些字段会触发重组。
    var messages: List<ChatMessage> by mutableStateOf(initialMessages)
        private set

    var model: ModelOption by mutableStateOf(defaultModels.first())
        private set

    var effort: Effort by mutableStateOf(Effort.BALANCED)
        private set

    val models: List<ModelOption> = defaultModels

    fun chooseModel(m: ModelOption) { model = m }
    fun chooseEffort(e: Effort) { effort = e }

    /** 追加一条用户消息，并返回它的 id。 */
    fun addUser(text: String): String {
        val id = "u-${System.nanoTime()}"
        messages = messages + ChatMessage(id = id, role = ChatMessage.Role.USER, text = text)
        return id
    }

    /** 开始一条助手消息（streaming = true）。 */
    fun beginAssistant(): String {
        val id = "a-${System.nanoTime()}"
        messages = messages + ChatMessage(
            id = id,
            role = ChatMessage.Role.ASSISTANT,
            text = "",
            streaming = true,
        )
        return id
    }

    /** 往指定助手消息追加文本 —— 模拟 token 级流式。 */
    fun appendText(id: String, delta: String) {
        messages = messages.map {
            if (it.id == id) it.copy(text = it.text + delta) else it
        }
    }

    /** 标记一条助手消息结束。 */
    fun finishAssistant(id: String) {
        messages = messages.map {
            if (it.id == id) it.copy(streaming = false) else it
        }
    }

    /** 「重新生成」：就地清空并重开流式，不新开一轮。 */
    fun regenerate(id: String) {
        messages = messages.map {
            if (it.id == id) it.copy(text = "", streaming = true) else it
        }
    }

    /** 编辑用户消息：更新文本、丢弃其后所有消息（单轮语义），返回该消息 id。 */
    fun editUser(id: String, newText: String): String {
        messages = messages.map {
            if (it.id == id) it.copy(text = newText, editing = null) else it
        } + emptyList()
        return id
    }

    fun startEdit(id: String) {
        messages = messages.map { if (it.id == id) it.copy(editing = it.text) else it }
    }

    fun updateEdit(id: String, text: String) {
        messages = messages.map { if (it.id == id) it.copy(editing = text) else it }
    }

    fun cancelEdit(id: String) {
        messages = messages.map { if (it.id == id) it.copy(editing = null) else it }
    }

    companion object {
        val defaultModels: List<ModelOption> = listOf(
            ModelOption(
                id = "claude-sonnet-4.5",
                name = "Claude Sonnet 4.5",
                blurb = "日常对话和写作最平衡，速度快",
            ),
            ModelOption(
                id = "claude-opus-4.5",
                name = "Claude Opus 4.5",
                blurb = "复杂推理更稳，回答更长更细",
            ),
        )
    }
}
