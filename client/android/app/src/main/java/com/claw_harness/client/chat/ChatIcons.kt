package com.claw_harness.client.chat

import androidx.compose.foundation.layout.size
import androidx.compose.material3.Icon
import androidx.compose.material3.LocalContentColor
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.unit.dp

/**
 * 界面用到的少量图标，自绘成 [ImageVector]（24×24 viewport），
 * 不用 material-icons 依赖 —— 本机无法访问 Google Maven，且只用到这几个。
 */
object ChatIcons {

    private fun path(d: String): ImageVector = ImageVector.Builder(
        name = "icon",
        defaultWidth = 24.dp,
        defaultHeight = 24.dp,
        viewportWidth = 24f,
        viewportHeight = 24f,
    ).apply {
        addPath(
            pathData = PathParser().parsePathString(d).toNodes(),
            fill = SolidColor(Color.Black),
        )
    }.build()

    val Menu: ImageVector = path(
        "M3 6h18v2H3V6zm0 5h18v2H3v-2zm0 5h18v2H3v-2z",
    )

    val Plus: ImageVector = path(
        "M11 11V5h2v6h6v2h-6v6h-2v-6H5v-2h6z",
    )

    val Close: ImageVector = path(
        "M18.3 5.71 12 12.01l6.3 6.3-1.42 1.41L10.59 13.4 4.29 19.7 2.88 18.3 " +
            "9.17 12 2.88 5.7 4.3 4.29 10.59 10.6l6.3-6.3z",
    )

    val Send: ImageVector = path(
        "M3.4 20.4l17.45-7.48a1 1 0 000-1.84L3.4 3.6a.99.99 0 00-1.39.91L2 9.12c0 .5.37.93.87.99L17 12 2.87 13.88c-.5.07-.87.5-.87 1l.01 4.61c0 .71.73 1.2 1.39.91z",
    )

    /** 停止：方块。 */
    val Stop: ImageVector = path(
        "M6 6h12v12H6z",
    )

    val Mic: ImageVector = path(
        "M12 14a3 3 0 003-3V5a3 3 0 00-6 0v6a3 3 0 003 3zm5.3-3c0 3-2.54 5.1-5.3 5.1S6.7 14 6.7 11H5c0 3.41 2.72 6.23 6 6.72V21h2v-3.28c3.28-.48 6-3.3 6-6.72h-1.7z",
    )

    /** 语音模式：声波/波形。 */
    val VoiceMode: ImageVector = path(
        "M12 3a4 4 0 00-4 4v5a4 4 0 008 0V7a4 4 0 00-4-4zm7 9h-2a5 5 0 01-10 0H5a7 7 0 006 6.92V21h2v-2.08A7 7 0 0019 12z",
    )

    val Copy: ImageVector = path(
        "M16 1H4a2 2 0 00-2 2v14h2V3h12V1zm3 4H8a2 2 0 00-2 2v14a2 2 0 002 2h11a2 2 0 002-2V7a2 2 0 00-2-2zm0 16H8V7h11v14z",
    )

    val Regenerate: ImageVector = path(
        "M17.65 6.35A8 8 0 0012 4a8 8 0 00-7.75 6h2.08A6 6 0 0112 6a5.98 5.98 0 014.22 1.78L13 11h7V4l-2.35 2.35zM6.35 17.65A7.96 7.96 0 0012 20a8 8 0 007.75-6h-2.08A6 6 0 0112 18a5.98 5.98 0 01-4.22-1.78L11 13H4v7l2.35-2.35z",
    )

    val Edit: ImageVector = path(
        "M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zM20.71 7.04a1 1 0 000-1.41l-2.34-2.34a1 1 0 00-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z",
    )

    val ChevronDown: ImageVector = path(
        "M7.41 8.59L12 13.17l4.59-4.58L18 10l-6 6-6-6 1.41-1.41z",
    )

    val Check: ImageVector = path(
        "M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z",
    )

    val Search: ImageVector = path(
        "M15.5 14h-.79l-.28-.27a6.5 6.5 0 10-.7.7l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0A4.5 4.5 0 1114 9.5 4.5 4.5 0 019.5 14z",
    )

    val Camera: ImageVector = path(
        "M9 2L7.17 4H4a2 2 0 00-2 2v12a2 2 0 002 2h16a2 2 0 002-2V6a2 2 0 00-2-2h-3.17L15 2H9zm3 15a5 5 0 110-10 5 5 0 010 10z",
    )

    val File: ImageVector = path(
        "M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8l-6-6zm4 18H6V4h7v5h5v11z",
    )

    val Globe: ImageVector = path(
        "M12 2a10 10 0 100 20 10 10 0 000-20zm.9 17.95v-.95a2 2 0 01-2-2v-1l-4.54-4.54A8.01 8.01 0 0111 4.07V5a2 2 0 002 2h2v2a1 1 0 001 1h2v1.36a8.02 8.02 0 01-5.1 10.59z",
    )

    /** 隐身（不保存）：斜杠的眼睛。 */
    val Ghost: ImageVector = path(
        "M2.7 3.9L4.1 2.5l17.4 17.4-1.4 1.4-3.1-3.1A9.9 9.9 0 0112 19a10 10 0 01-8.6-5.1L3 12l1.6-1.9A9.8 9.8 0 016.2 7.8L3.4 5l-.7-1.1zM12 7a5 5 0 014.9 4l-.4-.4L9.4 8.5A5 5 0 0112 7z",
    )

    /** 跳到底部：向下箭头。 */
    val JumpDown: ImageVector = path(
        "M11 16.59V4h2v12.59l3.3-3.3 1.4 1.41L12 20.4l-5.7-5.7 1.4-1.41L11 16.59z",
    )
}

/** 用当前内容色画一个图标。 */
@Composable
fun ChatIcon(
    icon: ImageVector,
    modifier: Modifier = Modifier,
    size: Int = 22,
    tint: Color = LocalContentColor.current,
) {
    Icon(
        imageVector = icon,
        contentDescription = null,
        tint = tint,
        modifier = modifier.size(size.dp),
    )
}
