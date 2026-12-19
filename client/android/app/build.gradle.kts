plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.compose.multiplatform)
}

android {
    namespace = "com.claw_harness.client"
    compileSdk {
        version = release(37)
    }

    defaultConfig {
        applicationId = "com.claw_harness.client"
        minSdk = 24
        targetSdk = 37
        versionCode = 1
        versionName = "1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        // AG-UI endpoint. Override per build with -PAGUI_URL=... or a local.properties entry.
        val aguiUrl = providers.gradleProperty("AGUI_URL").orElse("http://10.0.2.2:8000/agui")
        val aguiToken = providers.gradleProperty("AGUI_BEARER_TOKEN").orElse("")
        val aguiThreadId = providers.gradleProperty("AGUI_THREAD_ID").orElse("default")
        val aguiSystemPrompt = providers.gradleProperty("AGUI_SYSTEM_PROMPT").orElse("")
        buildConfigField("String", "AGUI_URL", "\"${aguiUrl.get()}\"")
        buildConfigField("String", "AGUI_BEARER_TOKEN", "\"${aguiToken.get()}\"")
        buildConfigField("String", "AGUI_THREAD_ID", "\"${aguiThreadId.get()}\"")
        buildConfigField("String", "AGUI_SYSTEM_PROMPT", "\"${aguiSystemPrompt.get()}\"")
    }

    buildTypes {
        release {
            optimization {
                enable = true
                packageScope = setOf("androidx.**", "kotlin.**", "kotlinx.**")
            }
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    kotlin {
        compilerOptions {
            jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_11)
        }
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation(libs.androidx.appcompat)
    implementation(libs.androidx.core.ktx)
    implementation(libs.material)
    implementation(libs.androidx.activity.compose)

    // Compose Multiplatform artifacts — the same family agui-material3 compiles against.
    implementation(compose.material3)
    implementation(compose.foundation)
    implementation(compose.runtime)
    implementation(compose.ui)

    implementation(libs.kotlinx.serialization.json)
    implementation(libs.kotlinx.coroutines.android)

    // ktor types (HttpClient) show up in kotlin-client's public signatures but it declares them
    // runtime-scoped, so the compiler needs them on the classpath directly.
    implementation(libs.ktor.client.core)
    implementation(libs.ktor.client.android)
    implementation(libs.ktor.client.content.negotiation)
    implementation(libs.ktor.serialization.kotlinx.json)

    // AG-UI client stack — all three must stay on the same version (0.3.0).
    implementation(libs.agui.material3)
    implementation(libs.agui.agent)
    implementation(libs.agui.markdown)

    testImplementation(libs.junit)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(libs.androidx.junit)
}
