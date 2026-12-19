package com.claw_harness.client.agui

import android.util.Log
import io.ktor.client.HttpClient
import io.ktor.client.engine.android.Android
import io.ktor.client.plugins.HttpTimeout
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.client.plugins.sse.SSE
import io.ktor.client.request.post
import io.ktor.client.request.setBody
import io.ktor.http.ContentType
import io.ktor.http.contentType
import io.ktor.serialization.kotlinx.json.json
import kotlinx.coroutines.launch
import kotlinx.serialization.json.Json

/**
 * Diagnostic probe: a raw Ktor SSE post to the same endpoint, with none of the AG-UI
 * machinery. Used to tell whether a hang is in the transport (Ktor) or above it (AG-UI).
 */
object KtorProbe {
    private const val TAG = "AguiChatScreen"

    fun run(url: String, scope: kotlinx.coroutines.CoroutineScope) {
        scope.launch {
            val client = HttpClient(Android) {
                install(ContentNegotiation) { json(Json { ignoreUnknownKeys = true }) }
                install(SSE)
                install(HttpTimeout) {
                    connectTimeoutMillis = 5000
                    requestTimeoutMillis = 15000
                }
            }
            try {
                Log.i(TAG, "probe: connecting to $url")
                val response = client.post(url) {
                    contentType(ContentType.Application.Json)
                    setBody("""{"threadId":"probe","runId":"probe","messages":[],"tools":[],"context":[],"state":{},"forwardedProps":{}}""")
                }
                Log.i(TAG, "probe: got response status=${response.status}")
            } catch (e: Throwable) {
                Log.e(TAG, "probe: failed: ${e::class.simpleName}: ${e.message}", e)
            } finally {
                client.close()
            }
        }
    }
}
