// Top-level build file where you can add configuration options common to all sub-projects/modules.
plugins {
    alias(libs.plugins.android.application) apply false
    // AGP 9.0+ has built-in Kotlin support: org.jetbrains.kotlin.android is neither
    // needed nor allowed here. The Compose and serialization compiler plugins stay.
    alias(libs.plugins.kotlin.compose) apply false
    alias(libs.plugins.kotlin.serialization) apply false
    alias(libs.plugins.compose.multiplatform) apply false
}
