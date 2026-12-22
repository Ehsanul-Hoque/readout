import com.android.build.api.dsl.ApkSigningConfig
import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.ksp)
}

// Signing keys never live in the repository. CI passes the release key in environment variables (from GitHub
// secrets); the author's machines keep their keystores in the gitignored secrets/ folder, with paths and passwords
// in the gitignored local.properties. With neither (a fresh clone, a pull request), debug builds use the default
// debug key and release builds are left unsigned.

/** A keystore and the passwords to use it. Not a data class, so the passwords can't end up in a log via toString. */
class Key(
    val path: String,
    val storePassword: String,
    val alias: String,
    val keyPassword: String,
)

/** The key named by four settings (path, store password, alias, key password): null if the path isn't set. */
fun key(
    names: List<String>,
    lookup: (String) -> String?,
): Key? {
    val values = names.map { name -> lookup(name)?.takeIf { it.isNotBlank() } }
    if (values[0] == null) return null
    val missing = names.filterIndexed { i, _ -> values[i] == null }
    check(missing.isEmpty()) { "${names[0]} is set, but not ${missing.joinToString()}" }
    val (path, storePassword, alias, keyPassword) = values.map { it!! }
    return Key(path, storePassword, alias, keyPassword)
}

val localProperties =
    Properties().apply {
        rootProject
            .file("local.properties")
            .takeIf { it.exists() }
            ?.inputStream()
            ?.use { load(it) }
    }

fun localKey(set: String) =
    key(listOf("keystore.$set.path", "keystore.$set.password", "key.$set.alias", "key.$set.password")) {
        localProperties.getProperty(it)
    }

val ciKey =
    key(listOf("READOUT_KEYSTORE_PATH", "READOUT_KEYSTORE_PASSWORD", "READOUT_KEY_ALIAS", "READOUT_KEY_PASSWORD")) {
        providers.environmentVariable(it).orNull
    }

/** Release builds: CI's key, else the author's prod key, else the dev key (for trying a release build locally). */
val releaseKey = ciKey ?: localKey("prod") ?: localKey("dev")

/** Debug builds from any of the author's machines share the dev key, so each installs over the others. */
val debugKey = localKey("dev")

/** The release tag's version (`-Preadout.version=1.2.3`, or `1.0.0-rc.1`); null for local builds, which stay 0.1.0. */
val releaseVersion = providers.gradleProperty("readout.version").orNull

/** X.Y.Z[-suffix] → X·10000 + Y·100 + Z: the same tag always gives the same code, a higher version a higher one. */
fun versionCodeOf(version: String): Int {
    val match =
        Regex("""(\d+)\.(\d{1,2})\.(\d{1,2})(-[0-9A-Za-z.]+)?""").matchEntire(version)
            ?: error("readout.version must be X.Y.Z with an optional -suffix, minor and patch at most 99: $version")
    val (major, minor, patch) = match.destructured
    return major.toInt() * 10_000 + minor.toInt() * 100 + patch.toInt()
}

fun ApkSigningConfig.signWith(key: Key) {
    storeFile = rootProject.file(key.path)
    storePassword = key.storePassword
    keyAlias = key.alias
    keyPassword = key.keyPassword
}

android {
    namespace = "dev.ehsanfahad.readout"
    // Compose 1.13 needs the 37.1 platform or later; 37.2 is the newest installed.
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }

    defaultConfig {
        applicationId = "dev.ehsanfahad.readout"
        minSdk = 26
        targetSdk = 36
        versionCode = releaseVersion?.let(::versionCodeOf) ?: 1
        versionName = releaseVersion ?: "0.1.0"
    }

    signingConfigs {
        debugKey?.let { getByName("debug").signWith(it) }
        releaseKey?.let { create("release").signWith(it) }
    }

    buildTypes {
        debug {
            // The local backend, reached through `adb reverse tcp:8000 tcp:8000` on a phone or the emulator.
            buildConfigField("String", "BASE_URL", "\"http://localhost:8000\"")
        }
        release {
            val releaseBaseUrl = providers.gradleProperty("readout.releaseBaseUrl").get()
            buildConfigField("String", "BASE_URL", "\"$releaseBaseUrl\"")
            // R8: shrink, optimise and obfuscate the code, and drop unused resources. The libraries ship their own
            // keep rules; proguard-rules.pro holds only what a release build proved missing.
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = signingConfigs.findByName("release")
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    testOptions {
        unitTests.isIncludeAndroidResources = true
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    implementation(libs.compose.ui.tooling.preview)
    debugImplementation(libs.compose.ui.tooling)

    implementation(libs.retrofit)
    implementation(libs.retrofit.kotlinx.serialization)
    implementation(libs.okhttp)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.datastore.preferences)
    implementation(libs.media3.exoplayer)
    implementation(libs.media3.session)
    implementation(libs.media3.datasource.okhttp)
    implementation(libs.room.runtime)
    implementation(libs.room.ktx)
    ksp(libs.room.compiler)

    testImplementation(libs.junit)
    testImplementation(libs.robolectric)
    testImplementation(libs.okhttp.mockwebserver)
    testImplementation(libs.kotlinx.coroutines.test)
}
