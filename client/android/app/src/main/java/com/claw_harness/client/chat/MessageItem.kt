package com.claw_harness.client.chat

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue

/** 用户消息：右对齐暖色气泡；编辑态时替换为文本框 + 保存/取消。 */
@Composable
fun UserMessageItem(
    message: ChatMessage,
    onStartEdit: () -> Unit,
    onEditChange: (String) -> Unit,
    onEditSave: () -> Unit,
    onEditCancel: () -> Unit,
    modifier: Modifier = Modifier,
) {
    if (message.editing != null) {
        Column(
            modifier = modifier.fillMaxWidth().padding(vertical = 6.dp),
            horizontalAlignment = Alignment.End,
        ) {
            Surface(
                shape = RoundedCornerShape(18.dp),
                color = MaterialTheme.colorScheme.secondaryContainer,
                contentColor = MaterialTheme.colorScheme.onSecondaryContainer,
                modifier = Modifier.fillMaxWidth(0.86f),
            ) {
                BasicTextField(
                    value = message.editing,
                    onValueChange = onEditChange,
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
                    textStyle = TextStyle(
                        color = MaterialTheme.colorScheme.onSecondaryContainer,
                        fontSize = 16.sp,
                        lineHeight = 22.sp,
                    ),
                    cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
                    maxLines = 8,
                )
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TextButton(onClick = onEditCancel) { Text("取消") }
                Button(onClick = onEditSave) { Text("保存并重发") }
            }
        }
    } else {
        Row(
            modifier = modifier.fillMaxWidth().padding(vertical = 6.dp),
            horizontalArrangement = Arrangement.End,
        ) {
            Surface(
                shape = RoundedCornerShape(18.dp),
                color = MaterialTheme.colorScheme.secondaryContainer,
                contentColor = MaterialTheme.colorScheme.onSecondaryContainer,
            ) {
                Text(
                    text = message.text,
                    style = MaterialTheme.typography.bodyLarge,
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
                )
            }
        }
        // 用户消息操作：编辑
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.End,
        ) {
            ChatActionButton(icon = ChatIcons.Edit, label = "编辑", onClick = onStartEdit)
        }
    }
}

/**
 * 助手消息：全宽正文，Markdown 渲染，流式时在末尾显示光标；
 * 下方操作条：复制 / 原地重新生成。
 */
@Composable
fun AssistantMessageItem(
    message: ChatMessage,
    onCopy: () -> Unit,
    onRegenerate: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.fillMaxWidth().padding(vertical = 8.dp)) {
        ChatMarkdown(
            source = message.text,
            streaming = message.streaming,
            modifier = Modifier.fillMaxWidth(),
            textStyle = TextStyle(
                color = MaterialTheme.colorScheme.onSurface,
                fontSize = 16.sp,
                lineHeight = 25.sp,
            ),
        )
        if (message.streaming) {
            StreamingCaret()
        }
        Row(
            modifier = Modifier.padding(top = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(2.dp),
        ) {
            ChatActionButton(icon = ChatIcons.Copy, label = "复制", onClick = onCopy)
            ChatActionButton(
                icon = ChatIcons.Regenerate,
                label = "重新生成",
                onClick = onRegenerate,
                enabled = !message.streaming,
            )
        }
    }
}

/** 流式光标：一个缓慢闪动的竖条。 */
@Composable
private fun StreamingCaret() {
    val blink = rememberBlink()
    Box(
        modifier = Modifier
            .padding(top = 2.dp)
            .size(width = 8.dp, height = 16.dp)
            .then(Modifier),
    ) {
        if (blink) {
            Surface(
                modifier = Modifier.size(width = 8.dp, height = 16.dp),
                shape = RoundedCornerShape(2.dp),
                color = MaterialTheme.colorScheme.primary,
            ) {}
        }
    }
}

@Composable
private fun rememberBlink(): Boolean {
    var on by remember { mutableStateOf(true) }
    androidx.compose.runtime.LaunchedEffect(Unit) {
        while (true) {
            kotlinx.coroutines.delay(480)
            on = !on
        }
    }
    return on
}

/** 小型操作按钮（图标 + 文字）。 */
@Composable
private fun ChatActionButton(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    label: String,
    onClick: () -> Unit,
    enabled: Boolean = true,
) {
    val tint = if (enabled) MaterialTheme.colorScheme.onSurfaceVariant
    else MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.4f)
    Surface(
        onClick = onClick,
        enabled = enabled,
        shape = RoundedCornerShape(10.dp),
        color = androidx.compose.ui.graphics.Color.Transparent,
        contentColor = tint,
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            ChatIcon(icon, size = 16, tint = tint)
            Text(text = label, style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Medium)
        }
    }
}
