import java.net.URI
import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.ksp)
    alias(libs.plugins.hilt)
    alias(libs.plugins.room)
}

/** Lee un archivo .properties de android/ si existe (keystore.properties, local.properties). */
fun propertiesOf(name: String): Properties = Properties().apply {
    val file = rootProject.file(name)
    if (file.isFile) file.inputStream().use { load(it) }
}

val keystoreProps = propertiesOf("keystore.properties")
val localProps = propertiesOf("local.properties")

// Dirección de la API en release, por orden: -PapiBaseUrl=…, gv.apiBaseUrl en local.properties
// o en keystore.properties, y si no, el servicio de render.yaml.
val releaseApiBaseUrl: String = (
    providers.gradleProperty("apiBaseUrl").orNull
        ?: localProps.getProperty("gv.apiBaseUrl")
        ?: keystoreProps.getProperty("gv.apiBaseUrl")
        ?: "https://gymvisual-api.onrender.com/api/v1/"
    ).trim().let { if (it.endsWith("/")) it else "$it/" }

// Un APK de release no debe hablar en claro con un servidor real: http solo hacia el propio
// teléfono o el ordenador del emulador (lo mismo que permite network_security_config de release).
run {
    val uri = URI(releaseApiBaseUrl)
    val local = uri.host in setOf("127.0.0.1", "10.0.2.2")
    require(uri.scheme == "https" || (uri.scheme == "http" && local)) {
        "apiBaseUrl debe ser https:// (o http://127.0.0.1 / http://10.0.2.2 para pruebas): $releaseApiBaseUrl"
    }
}

android {
    namespace = "com.gymvisual.app"
    compileSdk = 37

    defaultConfig {
        applicationId = "com.gymvisual.app"
        minSdk = 26
        targetSdk = 37
        versionCode = 1
        versionName = "0.1.0"

        // En desarrollo la app habla con la API del ordenador por un túnel de adb:
        //   adb reverse tcp:8000 tcp:8000
        // Sirve igual en el emulador y en un teléfono conectado por USB.
        buildConfigField("String", "API_BASE_URL", "\"http://127.0.0.1:8000/api/v1/\"")
    }

    // Firma de release con android/keystore.properties (no está en git). Si falta, el APK
    // de release se genera sin firmar en lugar de fallar.
    val hasKeystore = keystoreProps.getProperty("storeFile") != null
    signingConfigs {
        if (hasKeystore) {
            create("release") {
                storeFile = rootProject.file(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            buildConfigField("String", "API_BASE_URL", "\"$releaseApiBaseUrl\"")
            if (hasKeystore) signingConfig = signingConfigs.getByName("release")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    // Esquemas de Room en git: hacen falta para escribir migraciones sin perder datos del teléfono.
    room {
        schemaDirectory("$projectDir/schemas")
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.kotlinx.serialization.json)

    implementation(libs.retrofit)
    implementation(libs.retrofit.kotlinx.serialization)
    implementation(libs.okhttp)
    implementation(libs.androidx.datastore.preferences)
    implementation(libs.coil.compose)
    implementation(libs.coil.network.okhttp)
    implementation(libs.hilt.android)
    ksp(libs.hilt.compiler)
    implementation(libs.androidx.hilt.viewmodel.compose)

    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)
    implementation(libs.androidx.work.runtime)
    implementation(libs.androidx.hilt.work)
    ksp(libs.androidx.hilt.compiler)

    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.ui.graphics)
    implementation(libs.compose.ui.tooling.preview)
    implementation(libs.compose.material3)
    implementation(libs.compose.material.icons.core)
    debugImplementation(libs.compose.ui.tooling)

    testImplementation(libs.junit)
}
