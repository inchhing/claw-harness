package com.claw_harness.client.chat

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.isSpecified
import androidx.compose.ui.unit.sp
import org.intellij.markdown.MarkdownElementTypes
import org.intellij.markdown.MarkdownTokenTypes
import org.intellij.markdown.ast.ASTNode
import org.intellij.markdown.ast.getTextInNode
import org.intellij.markdown.flavours.gfm.GFMElementTypes
import org.intellij.markdown.flavours.gfm.GFMTokenTypes
import org.intellij.markdown.flavours.gfm.GFMFlavourDescriptor
import org.intellij.markdown.parser.CancellationToken
import org.intellij.markdown.parser.MarkdownParser

/**
 * Markdown 渲染器（自己实现，覆盖块级 + 行内），与 agui-markdown 相比的关键差别：
 * **代码块带语言标签与语法高亮**（agui-markdown 的那个是纯文本 BasicText）。
 *
 * 流式期间（[streaming] true）不会掩盖未闭合的语法 —— 解析器在未闭合 fence 上会把
 * 半截代码当内容画出来，这也是 ChatGPT/Claude 的行为。
 */
@Composable
fun ChatMarkdown(
    source: String,
    modifier: Modifier = Modifier,
    streaming: Boolean = false,
    textStyle: TextStyle = TextStyle(fontSize = 16.sp, lineHeight = 25.sp, color = LocalComposeTextContentColor()),
) {
    val blocks = remember(source) {
        val parser = MarkdownParser(
            GFMFlavourDescriptor(),
            assertionsEnabled = false,
            cancellationToken = CancellationToken.NonCancellable,
        )
        parser.buildMarkdownTreeFromString(source).children.filter {
            it.type != MarkdownTokenTypes.EOL &&
                it.type != MarkdownTokenTypes.WHITE_SPACE &&
                it.type != MarkdownElementTypes.LINK_DEFINITION
        }
    }
    Column(modifier = modifier, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        blocks.forEach { node -> Block(node, source, textStyle, streaming) }
    }
}

/** 取当前内容色（避免导入混乱）。 */
@Composable
private fun LocalComposeTextContentColor(): Color = androidx.compose.material3.LocalContentColor.current

@Composable
private fun Block(
    node: ASTNode,
    source: String,
    style: TextStyle,
    streaming: Boolean,
) {
    when (node.type) {
        MarkdownElementTypes.PARAGRAPH -> Prose(Inline(node, source, style), style)
        MarkdownElementTypes.ATX_1, MarkdownElementTypes.SETEXT_1 -> Heading(node, source, style, 1.6f)
        MarkdownElementTypes.ATX_2, MarkdownElementTypes.SETEXT_2 -> Heading(node, source, style, 1.32f)
        MarkdownElementTypes.ATX_3 -> Heading(node, source, style, 1.15f)
        MarkdownElementTypes.ATX_4 -> Heading(node, source, style, 1.02f)
        MarkdownElementTypes.ATX_5 -> Heading(node, source, style, 0.93f)
        MarkdownElementTypes.ATX_6 -> Heading(node, source, style, 0.86f)
        MarkdownElementTypes.UNORDERED_LIST, MarkdownElementTypes.ORDERED_LIST ->
            ListBlock(node, source, style, streaming)
        MarkdownElementTypes.BLOCK_QUOTE -> Quote(node, source, style, streaming)
        MarkdownElementTypes.CODE_FENCE -> CodeBlock(fenceContent(node, source), style)
        MarkdownElementTypes.CODE_BLOCK -> CodeBlock(indentedContent(node, source), style)
        MarkdownTokenTypes.HORIZONTAL_RULE -> Box(
            Modifier.fillMaxWidth().height(1.dp)
                .background(androidx.compose.material3.LocalContentColor.current.copy(alpha = 0.2f)),
        )
        GFMElementTypes.TABLE -> Table(node, source, style)
        else -> Prose(AnnotatedString(node.getTextInNode(source).toString()), style)
    }
}

@Composable
private fun Prose(text: AnnotatedString, style: TextStyle) {
    BasicText(text = text, style = style, modifier = Modifier.fillMaxWidth())
}

@Composable
private fun Heading(node: ASTNode, source: String, style: TextStyle, scale: Float) {
    val content = node.children.firstOrNull {
        it.type == MarkdownTokenTypes.ATX_CONTENT || it.type == MarkdownTokenTypes.SETEXT_CONTENT
    }
    val text = if (content != null) Inline(content, source, style) else Inline(node, source, style)
    val headingStyle = style.copy(
        fontSize = style.fontSize * scale,
        lineHeight = style.lineHeight * scale,
        fontWeight = FontWeight.Bold,
        color = androidx.compose.material3.LocalContentColor.current,
    )
    BasicText(text = text, style = headingStyle, modifier = Modifier.fillMaxWidth())
}

@Composable
private fun ListBlock(node: ASTNode, source: String, style: TextStyle, streaming: Boolean) {
    val ordered = node.type == MarkdownElementTypes.ORDERED_LIST
    val items = node.children.filter { it.type == MarkdownElementTypes.LIST_ITEM }
    val first = items.firstOrNull()?.children
        ?.firstOrNull { it.type == MarkdownTokenTypes.LIST_NUMBER }
        ?.getTextInNode(source)?.trim()?.toString()
    val start = first?.dropLast(1)?.toIntOrNull() ?: 1
    val delimiter = first?.lastOrNull() ?: '.'
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        items.forEachIndexed { index, item ->
            val marker = item.children.firstOrNull {
                it.type == MarkdownTokenTypes.LIST_NUMBER || it.type == MarkdownTokenTypes.LIST_BULLET
            }
            val checkBox = item.children.firstOrNull { it.type == GFMTokenTypes.CHECK_BOX }
            val label = buildString {
                append(if (ordered) "${start + index}$delimiter" else "•")
                if (checkBox != null) append(' ').append(checkBox.getTextInNode(source).trim())
            }
            Row(verticalAlignment = Alignment.Top) {
                Prose(AnnotatedString(label), style.copy(color = LocalComposeTextContentColor()), )
                Column(
                    modifier = Modifier.padding(start = 8.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    item.children.forEach { child ->
                        if (child !== marker && child !== checkBox) Block(child, source, style, streaming)
                    }
                }
            }
        }
    }
}

@Composable
private fun Quote(node: ASTNode, source: String, style: TextStyle, streaming: Boolean) {
    val bar = LocalContentColorAlpha(0.25f)
    Column(
        modifier = Modifier
            .drawBehind {
                val w = 3.dp.toPx()
                drawLine(bar, Offset(w / 2, 0f), Offset(w / 2, size.height), w)
            }
            .padding(start = 12.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        node.children.forEach { child ->
            when (child.type) {
                MarkdownTokenTypes.BLOCK_QUOTE, GFMTokenTypes.ALERT_TITLE -> Unit
                MarkdownElementTypes.PARAGRAPH ->
                    Prose(Inline(child, source, style), style.copy(fontStyle = FontStyle.Italic))
                else -> Block(child, source, style, streaming)
            }
        }
    }
}

@Composable
private fun Table(node: ASTNode, source: String, style: TextStyle) {
    val rows = node.children.filter { it.type == GFMElementTypes.HEADER || it.type == GFMElementTypes.ROW }
    val columns = rows.firstOrNull()?.children?.count { it.type == GFMTokenTypes.CELL } ?: 0
    val border = LocalContentColorAlpha(0.2f)
    Column(
        modifier = Modifier.fillMaxWidth().drawBehind {
            drawRect(border, style = androidx.compose.ui.graphics.drawscope.Stroke(1.dp.toPx()))
        },
    ) {
        rows.forEachIndexed { index, row ->
            val header = row.type == GFMElementTypes.HEADER
            Row(modifier = Modifier.fillMaxWidth()) {
                val cells = row.children.filter { it.type == GFMTokenTypes.CELL }
                repeat(maxOf(columns, cells.size)) { col ->
                    val cell = cells.getOrNull(col)
                    val raw = cell?.getTextInNode(source)?.trim()?.toString().orEmpty()
                    Prose(
                        AnnotatedString(raw),
                        if (header) style.copy(fontWeight = FontWeight.Bold) else style,
                    )
                    if (col < maxOf(columns, cells.size) - 1) {
                        Box(Modifier.padding(horizontal = 6.dp).height(1.dp))
                    }
                }
            }
            if (index < rows.lastIndex) {
                Box(Modifier.fillMaxWidth().height(1.dp).background(LocalContentColorAlpha(0.15f)))
            }
        }
    }
}

/** 代码块：带语言标签 + 复制按钮 + 轻量语法高亮。 */
@Composable
private fun CodeBlock(rawContent: String, style: TextStyle) {
    val (lang, body) = splitLang(rawContent)
    val clipboard = LocalClipboardManager.current
    var copied by remember { mutableStateOf(false) }
    val codeStyle = style.copy(
        fontFamily = FontFamily.Monospace,
        fontSize = 13.sp,
        lineHeight = 20.sp,
    )
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(
                color = androidx.compose.material3.LocalContentColor.current.copy(alpha = 0.06f),
                shape = RoundedCornerShape(10.dp),
            ),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            BasicText(
                text = lang.ifEmpty { "code" },
                style = codeStyle.copy(
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Medium,
                    color = LocalContentColorAlpha(0.6f),
                ),
            )
            androidx.compose.foundation.layout.Box(
                modifier = Modifier
                    .padding(4.dp)
                    .then(
                        Modifier.clickableNoIndication {
                            clipboard.setText(AnnotatedString(body))
                            copied = true
                        },
                    ),
            ) {
                BasicText(
                    text = if (copied) "已复制" else "复制",
                    style = codeStyle.copy(
                        fontSize = 11.sp,
                        color = LocalContentColorAlpha(0.75f),
                    ),
                )
            }
        }
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState())
                .padding(horizontal = 12.dp, vertical = 2.dp),
        ) {
            BasicText(text = highlight(body), style = codeStyle)
        }
        Box(Modifier.padding(bottom = 8.dp))
    }
}

/** 拆出 ```` ```lang ```` 的首行语言标签，剩下的为正文。 */
private fun splitLang(raw: String): Pair<String, String> {
    val nl = raw.indexOf('\n')
    if (nl < 0) return "" to raw
    val first = raw.substring(0, nl).trim()
    return first to raw.substring(nl + 1)
}

/** fence 内容提取，与 agui-markdown 的处理一致。 */
private fun fenceContent(node: ASTNode, source: String): String {
    val lines = mutableListOf<String>()
    var line = StringBuilder()
    var openingLine = true
    for (child in node.children) {
        when (child.type) {
            MarkdownTokenTypes.CODE_FENCE_END -> break
            MarkdownTokenTypes.EOL -> if (openingLine) openingLine = false else {
                lines += line.toString()
                line = StringBuilder()
            }
            MarkdownTokenTypes.CODE_FENCE_CONTENT -> line.append(child.getTextInNode(source))
            else -> Unit
        }
    }
    if (line.isNotEmpty()) lines += line.toString()
    return lines.joinToString("\n")
}

private fun indentedContent(node: ASTNode, source: String): String {
    val lines = mutableListOf<String>()
    var line: String? = null
    for (child in node.children) {
        when (child.type) {
            MarkdownTokenTypes.EOL -> {
                lines += line.orEmpty()
                line = null
            }
            MarkdownTokenTypes.CODE_LINE -> {
                val text = child.getTextInNode(source)
                var strip = 0
                if (text.startsWith("\t")) strip = 1 else while (strip < text.length && strip < 4 && text[strip] == ' ') strip++
                line = text.subSequence(strip, text.length).toString()
            }
            else -> Unit
        }
    }
    if (line != null) lines += line
    return lines.joinToString("\n")
}

// ─────────────────────────────────────────────────────────────────────────────
// 行内样式：**加粗**、*斜体*、`代码`、~~删除线~~、[链接](url)、以及自动 URL。

@Composable
private fun Inline(node: ASTNode, source: String, style: TextStyle): AnnotatedString {
    val accent = androidx.compose.material3.LocalContentColor.current
    return buildInlineText(node, source, accent, style)
}

/** 把一段行内 AST 画成 [AnnotatedString]。纯函数，便于单测。 */
internal fun buildInlineText(
    node: ASTNode,
    source: String,
    accent: Color,
    style: TextStyle,
): AnnotatedString = buildAnnotatedString {
    appendInline(node, source, this, accent, style)
}

private fun appendInline(
    node: ASTNode,
    source: String,
    builder: AnnotatedString.Builder,
    accent: Color,
    style: TextStyle,
) {
    // 按名字分发：GFM flavour 的 EMPH/STRONG 与 `MarkdownElementTypes` 同名但不是同一个
    // IElementType 实例，用常量做 when 分支匹配不到。
    when (node.type.name) {
        "STRONG" -> wrap(node, source, builder, accent, style, SpanStyle(fontWeight = FontWeight.Bold))
        "EMPH" -> wrap(node, source, builder, accent, style, SpanStyle(fontStyle = FontStyle.Italic))
        "STRIKETHROUGH" -> wrap(
            node, source, builder, accent, style,
            SpanStyle(textDecoration = TextDecoration.LineThrough),
        )
        "CODE_SPAN" -> {
            val raw = node.getTextInNode(source).toString().trim('`')
            builder.pushStyle(
                SpanStyle(
                    fontFamily = FontFamily.Monospace,
                    background = accent.copy(alpha = 0.1f),
                    // fontSize 可能未指定（TextStyle.Default），直接乘会抛 Unspecified 异常。
                    fontSize = if (style.fontSize.isSpecified) style.fontSize * 0.92f else androidx.compose.ui.unit.TextUnit.Unspecified,
                ),
            )
            builder.append(raw)
            builder.pop()
        }
        "INLINE_LINK" -> {
            val linkText = node.children.firstOrNull { it.type.name == "LINK_TEXT" }
            val text = linkText?.getTextInNode(source)?.toString()
                ?: node.getTextInNode(source).toString()
            builder.pushStyle(SpanStyle(color = accent, textDecoration = TextDecoration.Underline))
            builder.append(text.removeSurrounding("[", "]"))
            builder.pop()
        }
        "AUTOLINK" -> {
            val text = node.getTextInNode(source).toString().removeSurrounding("<", ">")
            builder.pushStyle(SpanStyle(color = accent, textDecoration = TextDecoration.Underline))
            builder.append(text)
            builder.pop()
        }
        else -> {
            if (node.children.isEmpty()) {
                builder.append(node.getTextInNode(source).toString())
            } else {
                node.children.forEach { appendInline(it, source, builder, accent, style) }
            }
        }
    }
}

private fun wrap(
    node: ASTNode,
    source: String,
    builder: AnnotatedString.Builder,
    accent: Color,
    style: TextStyle,
    span: SpanStyle,
) {
    builder.pushStyle(span)
    node.children.forEach { child ->
        // 强调定界符（`*` / `_`）是语法而不是文字，不能画出来。
        // 注意：不能写 `child.type == MarkdownElementTypes.EMPH` —— GFM flavour 里的
        // 元素类型与 `MarkdownElementTypes.EMPH` 同名但**不是同一个实例**（== 为 false）。
        // 所以按名字比较，并按文本内容判定：只有定界符的节点才跳过。
        if (isDelimiterToken(child, source)) return@forEach
        appendInline(child, source, builder, accent, style)
    }
    builder.pop()
}

/**
 * 强调定界符 token：`EMPH` 标记节点且文本只有 `*` / `_`。
 *
 * 按名字匹配、不依赖 `IElementType` 实例同一性 —— GFM flavour 的 EMPH 与
 * `MarkdownElementTypes.EMPH` 同名但不是同一个对象（== 为 false）。
 */
private fun isDelimiterToken(node: ASTNode, source: String): Boolean {
    if (node.type.name != "EMPH") return false
    val text = node.getTextInNode(source).toString()
    return text.isNotEmpty() && text.all { it == '*' || it == '_' }
}

// ─────────────────────────────────────────────────────────────────────────────
// 语法高亮：关键字 / 字符串 / 注释 / 数字 / 标点。轻量、无依赖。

private val KEYWORDS = setOf(
    "fun", "val", "var", "if", "else", "when", "for", "while", "return", "class", "object",
    "interface", "data", "sealed", "enum", "import", "package", "private", "public", "internal",
    "override", "open", "class", "try", "catch", "finally", "throw", "suspend", "null", "true",
    "false", "this", "super", "is", "as", "in", "do", "break", "continue", "const", "lateinit",
    "def", "from", "lambda", "None", "True", "False", "function", "let", "new", "async", "await",
    "export", "default", "switch", "case", "struct", "impl", "pub", "use", "mod", "fn", "mut",
    "string", "int", "bool", "void", "static", "final", "extends", "implements", "interface",
)

@Composable
private fun highlight(code: String): AnnotatedString {
    val base = androidx.compose.material3.LocalContentColor.current
    val kw = Color(0xFFD9A06A)          // 暖橙
    val str = Color(0xFFA5C09A)         // 绿
    val comment = Color(0xFF8A8178)     // 灰
    val num = Color(0xFFB9A7E0)         // 紫
    val punct = Color(0xFF9A9088)

    return buildAnnotatedString {
        var i = 0
        while (i < code.length) {
            val c = code[i]
            when {
                // 行注释 //
                c == '/' && i + 1 < code.length && code[i + 1] == '/' -> {
                    val end = code.indexOf('\n', i).let { if (it < 0) code.length else it }
                    pushStyle(SpanStyle(color = comment))
                    append(code.substring(i, end))
                    pop()
                    i = end
                }
                // 块注释 /* */
                c == '/' && i + 1 < code.length && code[i + 1] == '*' -> {
                    val end = code.indexOf("*/", i).let { if (it < 0) code.length else it + 2 }
                    pushStyle(SpanStyle(color = comment))
                    append(code.substring(i, end))
                    pop()
                    i = end
                }
                // 字符串
                c == '"' || c == '\'' -> {
                    var j = i + 1
                    while (j < code.length) {
                        if (code[j] == '\\') { j += 2; continue }
                        if (code[j] == c) { j++; break }
                        j++
                    }
                    pushStyle(SpanStyle(color = str))
                    append(code.substring(i, minOf(j, code.length)))
                    pop()
                    i = minOf(j, code.length)
                }
                // 数字
                c.isDigit() -> {
                    var j = i
                    while (j < code.length && (code[j].isDigit() || code[j] == '.' || code[j] == 'x' || code[j] == 'a' || code[j] == 'b' || code[j] == 'f' && j > i)) j++
                    pushStyle(SpanStyle(color = num))
                    append(code.substring(i, j))
                    pop()
                    i = j
                }
                // 标识符 / 关键字
                c.isLetter() || c == '_' -> {
                    var j = i
                    while (j < code.length && (code[j].isLetterOrDigit() || code[j] == '_')) j++
                    val word = code.substring(i, j)
                    pushStyle(SpanStyle(color = if (word in KEYWORDS) kw else base))
                    append(word)
                    pop()
                    i = j
                }
                // 标点
                !c.isWhitespace() && !c.isLetterOrDigit() -> {
                    pushStyle(SpanStyle(color = punct))
                    append(c)
                    pop()
                    i++
                }
                else -> {
                    append(c)
                    i++
                }
            }
        }
    }
}

@Composable
private fun LocalContentColorAlpha(alpha: Float): Color =
    androidx.compose.material3.LocalContentColor.current.copy(alpha = alpha)

/** 无涟漪点击（代码块里的小按钮用）。 */
private fun Modifier.clickableNoIndication(onClick: () -> Unit): Modifier =
    this.clickable(
        interactionSource = null,
        indication = null,
        onClick = onClick,
    )
