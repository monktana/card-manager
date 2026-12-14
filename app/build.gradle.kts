plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
    id("com.google.devtools.ksp")
}

android {
    namespace = "app.cardscanner"
    compileSdk = 37

    defaultConfig {
        // Eigene Paket-ID: Läuft bis zur Umstellung neben der alten Scanner-App, ohne sie zu ersetzen.
        applicationId = "app.cardmanager"
        minSdk = 35
        targetSdk = 37
        versionCode = 1
        versionName = "0.3-client"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    // Gemeinsamer Debug-Schlüssel im Repo, damit Builds von Mac und Windows sich gegenseitig
    // überschreiben können. Nur für Debug-Builds dieser privaten App, nie für einen Store.
    signingConfigs {
        getByName("debug") {
            storeFile = file("debug.keystore")
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        compose = true
    }

    // Migrationstests lesen die exportierten Schemas.
    sourceSets {
        getByName("androidTest").assets.srcDir("$projectDir/schemas")
    }
}

// Schema jeder Datenbankversion ins Repo, damit spätere Migrationen geprüft werden können.
ksp {
    arg("room.schemaLocation", "$projectDir/schemas")
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2026.09.00"))
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.activity:activity-compose:1.13.0")
    implementation("androidx.core:core-ktx:1.19.1")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.11.0")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.11.0")
    implementation("androidx.compose.material:material-icons-core:1.7.8")

    implementation("androidx.room:room-runtime:2.8.5")
    implementation("androidx.room:room-ktx:2.8.5")
    ksp("androidx.room:room-compiler:2.8.5")

    implementation("androidx.camera:camera-camera2:1.6.2")
    implementation("androidx.camera:camera-lifecycle:1.6.2")
    implementation("androidx.camera:camera-view:1.6.2")

    // Gebündeltes Modell für lateinische Schrift: läuft offline, ohne Play-Services-Download.
    implementation("com.google.mlkit:text-recognition:16.0.1")

    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.11.0")
    implementation("io.coil-kt.coil3:coil-compose:3.6.3")
    implementation("io.coil-kt.coil3:coil-network-okhttp:3.6.3")
    implementation("io.coil-kt.coil3:coil-svg:3.6.3")

    testImplementation("junit:junit:4.13.2")
    // Echtes org.json für JVM-Tests; das aus dem Android-SDK ist dort nur ein Gerüst.
    testImplementation("org.json:json:20250517")

    // Datenbanktests laufen auf dem Pixel: ./gradlew connectedDebugAndroidTest
    androidTestImplementation("androidx.test:runner:1.7.0")
    androidTestImplementation("androidx.test.ext:junit:1.3.0")
    androidTestImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.11.0")
    androidTestImplementation("androidx.room:room-testing:2.8.5")

    // room-testing liest die Schema-JSONs mit kotlinx-serialization 1.8. Die Test-APK übernimmt sonst
    // die 1.7.3 der App (über Room), und MigrationTest scheitert mit AbstractMethodError.
    constraints {
        implementation("org.jetbrains.kotlinx:kotlinx-serialization-core:1.8.1")
    }
}
