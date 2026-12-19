package com.claw_harness.client.chat

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDrawerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch

/**
 * 主聊天屏幕。
 *
 * 结构：
 * ```
 * ChatTheme {
 *     ModalNavigationDrawer(侧边栏) {
 *         Scaffold-like Column {
 *             顶栏（≡ / 标题 / 隐身幽灵 / ＋新对话）
 *             对话流（LazyColumn，尊重阅读，不强制追尾）
 *             跳到底部按钮（当用户上滑暂停追尾时出现）
 *             ComposerPill（浮动胶囊，流式时仍可用）
 *         }
 *     }
 * }
 * ```
 */
@Composable
fun ChatScreen(
    state: FakeChatState,
    modifier: Modifier = Modifier,
) {
    ChatTheme {
        Surface(
            modifier = modifier.fillMaxSize(),
            color = MaterialTheme.colorScheme.background,
        ) {
            ChatContent(state)
        }
    }
}

@Composable
private fun ChatContent(state: FakeChatState) {
    val drawer = rememberDrawerState(DrawerValue.Closed)
    val scope = rememberCoroutineScope()
    val listState = rememberLazyListState()

    var input by remember { mutableStateOf("") }
    var modelSheet by remember { mutableStateOf(false) }
    var plusSheet by remember { mutableStateOf(false) }
    var incognito by remember { mutableStateOf(false) }
    val messages = state.messages
    val streaming = messages.any { it.streaming }

    // ── 滚动尊重阅读：只有用户没上滑时才追尾 ─────────────────────────────
    val atBottom by remember {
        androidx.compose.runtime.derivedStateOf {
            val last = listState.layoutInfo.visibleItemsInfo.lastOrNull()
            last == null || last.index >= listState.layoutInfo.totalItemsCount - 1
        }
    }
    LaunchedEffect(messages.size, messages.lastOrNull()?.text?.length) {
        if (!messages.isEmpty() && atBottom) {
            // 直接跳到最后一项，不做 animate，避免流式时每帧动画抖动。
            listState.scrollToItem(messages.lastIndex)
        }
    }

    ModalNavigationDrawer(
        drawerState = drawer,
        drawerContent = {
            ChatDrawer(
                history = rememberHistory(),
                onNewChat = { /* 清空当前会话 */ },
            )
        },
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .navigationBarsPadding()
                .imePadding(),
        ) {
            TopBar(
                title = "今天 · 工作台",
                incognito = incognito,
                onToggleIncognito = { incognito = !incognito },
                onOpenDrawer = { scope.launch { drawer.open() } },
                onNewChat = { /* 新对话 */ },
            )

            Box(modifier = Modifier.weight(1f).fillMaxWidth()) {
                if (messages.isEmpty()) {
                    EmptyState()
                } else {
                    LazyColumn(
                        state = listState,
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = androidx.compose.foundation.layout.PaddingValues(
                            horizontal = 16.dp,
                            vertical = 8.dp,
                        ),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        items(
                            items = messages,
                            key = { it.id },
                        ) { message ->
                            when (message.role) {
                                ChatMessage.Role.USER -> UserMessageItem(
                                    message = message,
                                    onStartEdit = { state.startEdit(message.id) },
                                    onEditChange = { state.updateEdit(message.id, it) },
                                    onEditSave = {
                                        val text = message.editing?.trim().orEmpty()
                                        if (text.isNotEmpty()) {
                                            state.editUser(message.id, text)
                                        }
                                    },
                                    onEditCancel = { state.cancelEdit(message.id) },
                                )
                                ChatMessage.Role.ASSISTANT -> AssistantMessageItem(
                                    message = message,
                                    onCopy = { /* 复制正文 */ },
                                    onRegenerate = { state.regenerate(message.id) },
                                )
                            }
                        }
                    }

                    // 用户上滑后，底部浮出「跳到底部」圆钮
                    if (!atBottom && messages.isNotEmpty()) {
                        Box(
                            modifier = Modifier
                                .align(Alignment.BottomCenter)
                                .padding(bottom = 12.dp),
                        ) {
                            androidx.compose.material3.Surface(
                                onClick = {
                                    scope.launch { listState.animateScrollToItem(messages.lastIndex) }
                                },
                                shape = androidx.compose.foundation.shape.CircleShape,
                                color = MaterialTheme.colorScheme.surfaceContainerHigh,
                                contentColor = MaterialTheme.colorScheme.onSurface,
                            ) {
                                Box(modifier = Modifier.padding(10.dp)) {
                                    ChatIcon(ChatIcons.JumpDown, size = 20)
                                }
                            }
                        }
                    }
                }
            }

            // 隐身模式内联说明
            if (incognito) {
                Text(
                    text = "此对话不会被保存，也不会出现在历史中。",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 20.dp, vertical = 6.dp),
                )
            }

            ComposerPill(
                value = input,
                onValueChange = { input = it },
                onSend = {
                    val text = input.trim()
                    if (text.isNotEmpty()) {
                        state.addUser(text)
                        input = ""
                        val replyId = state.beginAssistant()
                        scope.launch { streamReply(state, replyId) }
                    }
                },
                onStop = { /* 停止生成 */ },
                onOpenPlusSheet = { plusSheet = true },
                onOpenModelSheet = { modelSheet = true },
                onMic = {},
                onVoiceMode = {},
                model = state.model,
                effort = state.effort,
                assistantStreaming = streaming,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 12.dp, vertical = 8.dp),
            )
        }

        if (modelSheet) {
            ModelSheet(
                models = state.models,
                selected = state.model,
                effort = state.effort,
                onSelect = { state.chooseModel(it) },
                onEffort = { state.chooseEffort(it) },
                onDismiss = { modelSheet = false },
            )
        }
        if (plusSheet) {
            PlusSheet(
                capabilities = TalkCapabilities(),
                onCapabilities = {},
                onAddFile = { plusSheet = false },
                onCamera = { plusSheet = false },
                onDismiss = { plusSheet = false },
            )
        }
    }
}

/**
 * 空状态：衬线问候语，**唯一**视觉中心。
 * 不加快捷按钮、不加快捷提示卡片。
 */
@Composable
private fun EmptyState() {
    Box(
        modifier = Modifier.fillMaxSize().padding(horizontal = 32.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = greeting(),
            fontFamily = FontFamily.Serif,
            fontSize = 28.sp,
            lineHeight = 36.sp,
            fontWeight = FontWeight.Normal,
            color = MaterialTheme.colorScheme.onSurface,
        )
    }
}

/** 按时间段问候。 */
private fun greeting(): String {
    val hour = java.time.LocalTime.now().hour
    return when (hour) {
        in 5..11 -> "上午好"
        in 12..17 -> "下午好"
        in 18..22 -> "晚上好"
        else -> "夜深了"
    }
}

/** 顶栏：左侧抽屉开关 → 居中标题 → 右侧隐身幽灵 + 新对话。 */
@Composable
private fun TopBar(
    title: String,
    incognito: Boolean,
    onToggleIncognito: () -> Unit,
    onOpenDrawer: () -> Unit,
    onNewChat: () -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 6.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        IconAction(ChatIcons.Menu, "打开侧边栏", onOpenDrawer)
        Box(modifier = Modifier.weight(1f), contentAlignment = Alignment.Center) {
            Text(
                text = title,
                style = MaterialTheme.typography.titleMedium,
                maxLines = 1,
            )
        }
        // 隐身模式幽灵按钮（常驻、轻量）
        IconAction(
            icon = ChatIcons.Ghost,
            contentDescription = "不保存此对话",
            onClick = onToggleIncognito,
            tint = if (incognito) MaterialTheme.colorScheme.primary
            else MaterialTheme.colorScheme.onSurfaceVariant,
        )
        IconAction(ChatIcons.Plus, "新对话", onNewChat)
    }
}

@Composable
private fun IconAction(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    contentDescription: String,
    onClick: () -> Unit,
    tint: androidx.compose.ui.graphics.Color = MaterialTheme.colorScheme.onSurfaceVariant,
) {
    Box(
        modifier = Modifier
            .clickable(onClick = onClick)
            .padding(10.dp),
        contentAlignment = Alignment.Center,
    ) {
        androidx.compose.material3.Icon(
            imageVector = icon,
            contentDescription = contentDescription,
            tint = tint,
            modifier = Modifier.size(22.dp),
        )
    }
}

@Composable
private fun ChatDrawer(
    history: List<ChatSessionSummary>,
    onNewChat: () -> Unit,
) {
    ModalDrawerSheet(
        drawerContainerColor = MaterialTheme.colorScheme.surfaceContainerLow,
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            // 搜索
            Surface(
                modifier = Modifier.fillMaxWidth().padding(bottom = 12.dp),
                shape = androidx.compose.foundation.shape.RoundedCornerShape(12.dp),
                color = MaterialTheme.colorScheme.surfaceContainerHigh,
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    ChatIcon(ChatIcons.Search, size = 18)
                    Text(
                        text = "搜索对话",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            // 最近对话列表
            Text(
                text = "最近",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(bottom = 4.dp),
            )
            history.forEach { item ->
                Text(
                    text = item.title,
                    style = MaterialTheme.typography.bodyMedium,
                    maxLines = 1,
                    modifier = Modifier.padding(vertical = 8.dp),
                )
            }
            // 底部常驻「新对话」—— 拇指可达
            androidx.compose.foundation.layout.Spacer(Modifier.weight(1f, fill = false))
            TextButton(
                onClick = onNewChat,
                modifier = Modifier.fillMaxWidth().padding(top = 12.dp),
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    ChatIcon(ChatIcons.Plus, size = 18)
                    Text(text = "新对话", style = MaterialTheme.typography.labelLarge)
                }
            }
        }
    }
}

@Composable
private fun rememberHistory(): List<ChatSessionSummary> = listOf(
    ChatSessionSummary("1", "关于 Kotlin 协程的讨论", "刚刚"),
    ChatSessionSummary("2", "Markdown 渲染方案", "昨天"),
    ChatSessionSummary("3", "Compose 滚动行为", "周一"),
)

/** 本地流式模拟：按字符逐字追加，模拟 token 级输出。 */
private suspend fun streamReply(state: FakeChatState, id: String) {
    val reply = buildString {
        append("当然可以。这是**流式输出**的演示：\n\n")
        append("- 输入框不受影响\n")
        append("- 可以继续输入下一条\n")
        append("- 上滑会暂停追尾\n\n")
        append("```kotlin\n")
        append("fun greet(name: String): String {\n")
        append("    return \"Hello, \$name\"\n")
        append("}\n")
        append("```\n\n")
        append("> 这是一段引用。")
    }
    for (i in reply.indices) {
        state.appendText(id, reply.substring(i, i + 1))
        kotlinx.coroutines.delay(28)
    }
    state.finishAssistant(id)
}
