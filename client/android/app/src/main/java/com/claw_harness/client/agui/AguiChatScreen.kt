package com.claw_harness.client.agui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.Button
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import android.util.Log
import androidx.compose.ui.unit.dp
import dev.ynagai.agui.agent.AgentSession
import dev.ynagai.agui.compose.AguiInterrupts
import dev.ynagai.agui.compose.AguiTranscript
import dev.ynagai.agui.markdown.MarkdownAguiTextRenderer
import dev.ynagai.agui.markdown.markdownAguiColors
import dev.ynagai.agui.markdown.markdownAguiTypography
import dev.ynagai.agui.material3.ProvideMaterial3Agui
import dev.ynagai.agui.model.RunState
import dev.ynagai.agui.model.UiResumeEntry
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch

/**
 * AG-UI 聊天界面。
 *
 * 结构（顺序不是风格问题）：
 * ```
 * MaterialTheme {
 *     Surface {                       // 必须 —— 否则 LocalContentColor 缺失，深色主题下文字画成黑色
 *         ProvideMaterial3Agui(      // 把 Material 3 的 slot 表和 textRenderer 放进 CompositionLocal
 *             textRenderer = markdownRenderer,
 *         ) {
 *             AguiTranscript(transcript)
 *             AguiInterrupts(pendingInterrupts, onResume)  // 在 transcript 之外：它是线程状态
 *         }
 *     }
 * }
 * ```
 *
 * @param session 会话。界面 collect 它的 `transcript` / `pendingInterrupts`，不持有自己的副本。
 */
@Composable
fun AguiChatScreen(
    session: AgentSession,
    modifier: Modifier = Modifier,
    listState: LazyListState = rememberLazyListState(),
) {
    val transcript by session.transcript.collectAsState()
    val interrupts by session.pendingInterrupts.collectAsState()
    val scope = rememberCoroutineScope()

    var input by remember { mutableStateOf("") }
    var sending by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var runJob by remember { mutableStateOf<Job?>(null) }
    var resuming by remember { mutableStateOf(value = false) }

    // `resume` 要求 entries 覆盖每一个挂起项。按 interrupt id 记下已答的，
    // 攒齐了再一次性交给 session.resume 去跑。
    var answered by remember { mutableStateOf<Map<String, UiResumeEntry>>(emptyMap()) }

    // Markdown 渲染器：colors / typography 两个 @Composable lambda 都必填。
    // 不传则默认黑字、忽略字号体系 —— Material 3 深色主题下会挂。
    // remember 住：它是 static CompositionLocal 的值，重建会让整条 transcript 每帧重解析。
    val renderer = remember {
        MarkdownAguiTextRenderer(
            colors = { markdownAguiColors(text = LocalContentColor.current) },
            typography = { markdownAguiTypography(base = LocalTextStyle.current) },
        )
    }

    val running = sending || (transcript.run is RunState.Running)

    // 流式追加时跟随到末尾
    LaunchedEffect(transcript.messages.size, transcript.messages.lastOrNull()?.parts?.size) {
        if (transcript.messages.isNotEmpty()) {
            listState.animateScrollToItem(transcript.messages.lastIndex)
        }
    }

    MaterialTheme {
        Surface(modifier = modifier.fillMaxSize()) {
            ProvideMaterial3Agui(textRenderer = renderer) {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .statusBarsPadding()
                        .navigationBarsPadding()
                        .imePadding(),
                ) {
                    Box(modifier = Modifier.weight(1f)) {
                        if (transcript.messages.isEmpty()) {
                            EmptyState()
                        } else {
                            AguiTranscript(
                                transcript = transcript,
                                modifier = Modifier.fillMaxSize(),
                                state = listState,
                            )
                        }
                    }

                    // 审批卡片。AguiInterrupts 放在 AguiTranscript 外面：
                    // interrupt 属于运行/线程，不属于任何一条消息。
                    if (interrupts.isNotEmpty()) {
                        AguiInterrupts(
                            interrupts = interrupts,
                            onResume = { entry ->
                                // agui-material3 的审批卡片已经构造好 UiResumeEntry：
                                // Approve → {"approved": true}，Decline → cancelled。
                                val answers = answered + (entry.interruptId to entry)
                                val allAnswered = interrupts.all { it.id in answers }
                                answered = answers

                                if (allAnswered && !resuming) {
                                    resuming = true
                                    scope.launch {
                                        try {
                                            error = null
                                            val state = session.resume(interrupts.mapNotNull { item -> answers[item.id] })
                                            error = (state as? RunState.Failed)?.message
                                            // resume 跑完（无论成败）后这轮答案作废，
                                            // 下次挂起重新从空开始攒。
                                            answered = emptyMap()
                                        } finally {
                                            resuming = false
                                        }
                                    }
                                }
                            },
                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                        )
                    }

                    error?.let { message ->
                        Text(
                            text = message,
                            color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.bodySmall,
                            modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
                        )
                    }

                    Composer(
                        value = input,
                        onValueChange = { input = it },
                        running = running,
                        onSend = {
                            val text = input.trim()
                            if (text.isNotEmpty() && !running) {
                                input = ""
                                error = null
                                KtorProbe.run("http://10.0.2.2:8000/agui", scope)
                                runJob = scope.launch {
                                    sending = true
                                    try {
                                        Log.i("AguiChatScreen", "send start: $text")
                                        val state = session.send(text)
                                        Log.i("AguiChatScreen", "send done: $state")
                                        error = (state as? RunState.Failed)?.message
                                    } catch (e: Throwable) {
                                        Log.e("AguiChatScreen", "send threw", e)
                                        error = e.message ?: e::class.simpleName
                                    } finally {
                                        sending = false
                                    }
                                }
                            }
                        },
                        onCancel = {
                            runJob?.cancel()
                            runJob = null
                        },
                    )
                }
            }
        }
    }
}

@Composable
private fun EmptyState() {
    Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Text(
            text = "有什么可以帮你的？",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun Composer(
    value: String,
    onValueChange: (String) -> Unit,
    running: Boolean,
    onSend: () -> Unit,
    onCancel: () -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        OutlinedTextField(
            value = value,
            onValueChange = onValueChange,
            modifier = Modifier.weight(1f),
            placeholder = { Text("发消息…") },
            maxLines = 6,
        )
        if (running) {
            TextButton(onClick = onCancel) { Text("停止") }
        } else {
            Button(onClick = onSend, enabled = value.isNotBlank()) { Text("发送") }
        }
    }
}
