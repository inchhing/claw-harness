package com.claw_harness.client.chat

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * 浮动胶囊输入区（composer pill）。
 *
 * 从左到右：占位符文本 → “+” 附件 → 「模型 · 强度」芯片 → 麦克风 → 语音模式 / 发送。
 * **发送按钮只在用户输入文字后出现**：它从语音模式按钮的位置切换而来，
 * 不是并排多一个按钮。
 *
 * 关键行为（底线）：流式传输期间输入框**不禁用**。输入、编辑、发送下一条都不受阻。
 */
@Composable
fun ComposerPill(
    value: String,
    onValueChange: (String) -> Unit,
    onSend: () -> Unit,
    onStop: () -> Unit,
    onOpenPlusSheet: () -> Unit,
    onOpenModelSheet: () -> Unit,
    onMic: () -> Unit,
    onVoiceMode: () -> Unit,
    model: ModelOption,
    effort: Effort,
    /** 助手是否正在流式输出。决定底部右侧显示“停止”。 */
    assistantStreaming: Boolean,
    modifier: Modifier = Modifier,
) {
    val hasText = value.isNotBlank()
    // 有文字时显示发送；正在流式时始终显示停止；两者都没有时显示麦克风/语音模式切换。
    val showSend = hasText && !assistantStreaming
    val showStop = assistantStreaming

    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(28.dp),
        color = MaterialTheme.colorScheme.surfaceContainerHigh,
        contentColor = MaterialTheme.colorScheme.onSurface,
        tonalElevation = 0.dp,
        shadowElevation = 0.dp,
        border = androidx.compose.foundation.BorderStroke(
            width = 1.dp,
            color = MaterialTheme.colorScheme.outlineVariant,
        ),
    ) {
        Column(modifier = Modifier.padding(horizontal = 8.dp, vertical = 6.dp)) {
            if (!hasText) {
                Text(
                    text = "给助手发消息",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(start = 12.dp, top = 6.dp),
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(2.dp),
            ) {
                // 1) “+” 附件
                PillIconButton(
                    icon = ChatIcons.Plus,
                    onClick = onOpenPlusSheet,
                    contentDescription = "添加附件与能力",
                )

                // 2) 模型 · 强度芯片
                Chip(
                    text = "${model.name} · ${effort.shortLabel}",
                    onClick = onOpenModelSheet,
                )

                // 3) 文本输入（始终可用，永不 disabled）
                BasicTextField(
                    value = value,
                    onValueChange = onValueChange,
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 40.dp, max = 120.dp)
                        .padding(horizontal = 6.dp),
                    textStyle = TextStyle(
                        color = MaterialTheme.colorScheme.onSurface,
                        fontSize = 16.sp,
                        lineHeight = 22.sp,
                    ),
                    cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
                    maxLines = 18,
                )

                // 4) 麦克风
                PillIconButton(icon = ChatIcons.Mic, onClick = onMic, contentDescription = "语音输入")

                // 5) 语音模式 / 发送 / 停止 —— 同一个位置
                when {
                    showStop -> PillIconButton(
                        icon = ChatIcons.Stop,
                        onClick = onStop,
                        contentDescription = "停止生成",
                        tint = MaterialTheme.colorScheme.onSurface,
                    )
                    showSend -> PillIconButton(
                        icon = ChatIcons.Send,
                        onClick = onSend,
                        contentDescription = "发送",
                        tint = MaterialTheme.colorScheme.onPrimary,
                        background = MaterialTheme.colorScheme.primary,
                    )
                    else -> PillIconButton(
                        icon = ChatIcons.VoiceMode,
                        onClick = onVoiceMode,
                        contentDescription = "语音模式",
                    )
                }
            }
        }
    }
}

@Composable
private fun PillIconButton(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    onClick: () -> Unit,
    contentDescription: String,
    tint: Color = MaterialTheme.colorScheme.onSurfaceVariant,
    background: Color = Color.Transparent,
) {
    Box(
        modifier = Modifier
            .size(40.dp)
            .then(
                if (background == Color.Transparent) Modifier else Modifier.background(background, CircleShape),
            )
            .clickable(onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        /** 用图标 + 语义描述（contentDescription 由 Icon 的 caller 读屏）。 */
        androidx.compose.material3.Icon(
            imageVector = icon,
            contentDescription = contentDescription,
            tint = tint,
            modifier = Modifier.size(22.dp),
        )
    }
}

@Composable
private fun Chip(text: String, onClick: () -> Unit) {
    Surface(
        modifier = Modifier
            .border(1.dp, MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(18.dp))
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(18.dp),
        color = MaterialTheme.colorScheme.surfaceContainerHigh,
        contentColor = MaterialTheme.colorScheme.onSurfaceVariant,
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = text,
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.Medium,
                maxLines = 1,
            )
            ChatIcon(ChatIcons.ChevronDown, size = 16, tint = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}
