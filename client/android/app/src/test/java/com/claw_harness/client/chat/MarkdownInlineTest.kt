package com.claw_harness.client.chat

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import org.intellij.markdown.MarkdownElementTypes
import org.intellij.markdown.ast.ASTNode
import org.intellij.markdown.flavours.gfm.GFMFlavourDescriptor
import org.intellij.markdown.parser.CancellationToken
import org.intellij.markdown.parser.MarkdownParser
import org.junit.Test

/**
 * 行内 Markdown → AnnotatedString。
 *
 * 这些测试直接拦住的 bug：强调定界符（`*`）作为 EMPH token 混在 STRONG 的孩子里，
 * 如果当成文字输出，屏幕上就会出现字面的 `**`。
 */
class MarkdownInlineTest {

    private fun parse(src: String): ASTNode =
        MarkdownParser(
            GFMFlavourDescriptor(),
            assertionsEnabled = false,
            cancellationToken = CancellationToken.NonCancellable,
        ).buildMarkdownTreeFromString(src as CharSequence)

    private val baseStyle = TextStyle.Default

    private fun plain(src: String): String {
        val root = parse(src)
        val paragraph = root.children.firstOrNull { it.type == MarkdownElementTypes.PARAGRAPH }
            ?: root
        return buildInlineText(paragraph, src, Color.Black, baseStyle).text
    }

    private fun bold(src: String): Boolean {
        val root = parse(src)
        val paragraph = root.children.firstOrNull { it.type == MarkdownElementTypes.PARAGRAPH } ?: root
        return buildInlineText(paragraph, src, Color.Black, baseStyle)
            .spanStyles.any { it.item.fontWeight == FontWeight.Bold }
    }

    @Test
    fun bold_renders_without_literal_asterisks() {
        val src = "当然可以。这是**流式输出**的演示："
        check(plain(src) == "当然可以。这是流式输出的演示：") { "got: ${plain(src)}" }
        check(bold(src)) { "expected a bold span" }
    }

    @Test
    fun bold_in_the_middle_of_a_paragraph_keeps_surrounding_text() {
        val src = "前**中**后"
        check(plain(src) == "前中后") { "got: ${plain(src)}" }
        check(bold(src))
    }

    @Test
    fun italics_drop_their_delimiters_too() {
        val src = "这是*斜体*文字"
        check(plain(src) == "这是斜体文字") { "got: ${plain(src)}" }
    }

    @Test
    fun code_span_keeps_layer_text_without_backticks() {
        val src = "改 `name` 字段"
        check(plain(src) == "改 name 字段") { "got: ${plain(src)}" }
    }

    @Test
    fun half_typed_bold_does_not_crash_and_keeps_text() {
        // 流式中间状态：`**` 未闭合
        val src = "这是**流式"
        val out = plain(src)
        check(out.contains("流式")) { "got: $out" }
    }

    @Test
    fun plain_text_passes_through() {
        check(plain("就没有标记") == "就没有标记")
    }

    @Test
    fun strong_delimiter_token_is_not_same_instance_as_markdown_element_type() {
        // 这个测试记录了一个坑：GFM flavour 的 EMPH 与 MarkdownElementTypes.EMPH
        // 同名但不是同一个 IElementType 实例，用 == 匹配不到。
        val src = "前**中**后"
        val root = parse(src)
        val paragraph = root.children.firstOrNull { it.type == MarkdownElementTypes.PARAGRAPH } ?: root
        var sawEmphByObjectButNotIdentity = false
        fun walk(n: ASTNode) {
            if (n.type.name == "EMPH" && n.type != MarkdownElementTypes.EMPH) {
                sawEmphByObjectButNotIdentity = true
            }
            n.children.forEach { walk(it) }
        }
        walk(paragraph)
        check(sawEmphByObjectButNotIdentity) {
            "expected GFM EMPH nodes to be distinct from MarkdownElementTypes.EMPH"
        }
    }
}
