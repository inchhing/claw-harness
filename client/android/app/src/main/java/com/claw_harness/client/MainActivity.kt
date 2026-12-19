package com.claw_harness.client

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.remember
import com.claw_harness.client.chat.ChatScreen
import com.claw_harness.client.chat.FakeChatState

/**
 * 基础聊天应用入口。
 *
 * 当前接的是 [FakeChatState]（本地内存模型，模拟流式输出），没有网络层 ——
 * 界面与传输解耦，接入真实后端时把 FakeChatState 换成一个会话模型即可。
 */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            val state = remember { FakeChatState() }
            ChatScreen(state = state)
        }
    }
}
