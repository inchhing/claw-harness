package com.claw_harness.client.chat

import org.intellij.markdown.MarkdownElementTypes
import org.intellij.markdown.MarkdownTokenTypes
import org.intellij.markdown.ast.ASTNode
import org.intellij.markdown.ast.getTextInNode
import org.intellij.markdown.flavours.gfm.GFMFlavourDescriptor
import org.intellij.markdown.parser.CancellationToken
import org.intellij.markdown.parser.MarkdownParser
import org.junit.Test

class MarkdownAstTest {
    private fun dump(src: String): String {
        val parser = MarkdownParser(
            GFMFlavourDescriptor(),
            assertionsEnabled = false,
            cancellationToken = CancellationToken.NonCancellable,
        )
        val root = parser.buildMarkdownTreeFromString(src as CharSequence)
        val out = StringBuilder()
        fun walk(n: ASTNode, d: Int) {
            out.append("  ".repeat(d)).append(n.type).append(" :: ")
                .append(n.getTextInNode(src).toString().replace("\n", "\\n")).append('\n')
            n.children.forEach { walk(it, d + 1) }
        }
        walk(root, 0)
        return out.toString()
    }

    @Test
    fun dumpParagraphWithBold() {
        val src = "当然可以。这是**流式输出**的演示："
        val out = dump(src)
        println("=== PARAGRAPH ===\n$out")
        // The AST must contain a STRONG node whose text excludes the ** markers.
        check(out.contains(MarkdownElementTypes.STRONG.name)) { "no STRONG node:\n$out" }
    }

    @Test
    fun dumpFence() {
        val src = "```kotlin\nfun greet(name: String): String {\n    return \"Hello, \$name\"\n}\n```"
        println("=== FENCE ===\n${dump(src)}")
    }

    @Test
    fun dumpHalfTypedBold() {
        // streaming: bold not closed yet — must not throw
        println("=== HALF ===\n${dump("这是**流式")}")
    }

    @Test
    fun dumpListAndQuote() {
        println("=== LIST ===\n${dump("- a\n- b\n\n> quote")}")
    }
}
