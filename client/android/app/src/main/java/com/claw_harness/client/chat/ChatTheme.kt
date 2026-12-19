package com.claw_harness.client.chat

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

/**
 * Claude 式暖色深色表面。
 *
 * 不是纯黑（#000），也不是冷灰 —— 底是带一点棕的炭色，往上叠的容器再暖一档。
 * 生硬的白字换成米白，正文用略低的对比，让长回复读起来不刺眼。
 */
private val WarmDark = darkColorScheme(
    primary = Color(0xFFD9A06A),          // 暖橙点缀（发送按钮/选中态）
    onPrimary = Color(0xFF2A1B0C),
    primaryContainer = Color(0xFF3A2A1E),
    onPrimaryContainer = Color(0xFFF0D3B0),

    secondary = Color(0xFFC9A88C),
    onSecondary = Color(0xFF2A1B10),
    secondaryContainer = Color(0xFF32271F),
    onSecondaryContainer = Color(0xFFE8D6C4),

    tertiary = Color(0xFF9AB58C),
    onTertiary = Color(0xFF1A2313),
    tertiaryContainer = Color(0xFF2A3524),
    onTertiaryContainer = Color(0xFFD2E3C4),

    background = Color(0xFF1F1B18),        // 暖炭
    onBackground = Color(0xFFE9E1D8),
    surface = Color(0xFF1F1B18),
    onSurface = Color(0xFFE9E1D8),
    surfaceVariant = Color(0xFF2A2521),
    onSurfaceVariant = Color(0xFFB3A99E),
    surfaceTint = Color(0xFFD9A06A),

    outline = Color(0xFF453E38),
    outlineVariant = Color(0xFF322C26),

    error = Color(0xFFF2A08A),
    onError = Color(0xFF3A1510),
    errorContainer = Color(0xFF4A241C),
    onErrorContainer = Color(0xFFF5C6B8),

    inverseSurface = Color(0xFFE9E1D8),
    inverseOnSurface = Color(0xFF1F1B18),
    inversePrimary = Color(0xFF8A5A2E),

    surfaceDim = Color(0xFF1A1613),
    surfaceBright = Color(0xFF2C2722),
    surfaceContainerLowest = Color(0xFF14110F),
    surfaceContainerLow = Color(0xFF221E1A),
    surfaceContainer = Color(0xFF282320),
    surfaceContainerHigh = Color(0xFF2F2A26),
    surfaceContainerHighest = Color(0xFF37312C),
)

/**
 * 衬线字用于空状态问候与助手正文标题，无衬线用于 UI 控件。
 * Android 上 `Serif` 映射到 Noto Serif —— 与 Claude 的衬线调性相符。
 */
private val ChatTypography = Typography(
    headlineMedium = TextStyle(
        fontFamily = FontFamily.Serif,
        fontWeight = FontWeight.Normal,
        fontSize = 30.sp,
        lineHeight = 38.sp,
    ),
    titleLarge = TextStyle(
        fontWeight = FontWeight.SemiBold,
        fontSize = 17.sp,
        lineHeight = 24.sp,
    ),
    titleMedium = TextStyle(
        fontWeight = FontWeight.Medium,
        fontSize = 15.sp,
        lineHeight = 22.sp,
    ),
    bodyLarge = TextStyle(
        fontSize = 16.sp,
        lineHeight = 25.sp,
    ),
    bodyMedium = TextStyle(
        fontSize = 14.sp,
        lineHeight = 22.sp,
    ),
    bodySmall = TextStyle(
        fontSize = 12.5.sp,
        lineHeight = 18.sp,
    ),
    labelLarge = TextStyle(
        fontWeight = FontWeight.Medium,
        fontSize = 13.sp,
        lineHeight = 18.sp,
    ),
    labelMedium = TextStyle(
        fontWeight = FontWeight.Medium,
        fontSize = 12.sp,
        lineHeight = 16.sp,
    ),
    labelSmall = TextStyle(
        fontWeight = FontWeight.Medium,
        fontSize = 11.sp,
        lineHeight = 14.sp,
    ),
)

/**
 * 设计稿只画了暖色深色表面，浅色主题不在范围内，所以这里恒用 [WarmDark]。
 */
@Composable
fun ChatTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = WarmDark,
        typography = ChatTypography,
        content = content,
    )
}
