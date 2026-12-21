package com.spacejump.app.update

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.provider.Settings
import android.widget.Toast
import androidx.core.content.FileProvider
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import com.spacejump.app.BuildConfig
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONObject
import java.io.File

/** Looks for a newer build on the project's GitHub Releases page, downloads it and opens the installer. */
object Updater {
    private const val REPO = "yourfriendy/voice-control"
    private val http = OkHttpClient()

    data class Release(val code: Int, val name: String, val apkUrl: String)

    /** The newest release, or null when there is none or the phone is offline. */
    fun latest(): Release? = try {
        val request = Request.Builder().url("https://api.github.com/repos/$REPO/releases/latest")
            .header("Accept", "application/vnd.github+json").build()
        http.newCall(request).execute().use { response ->
            if (!response.isSuccessful) return null
            val json = JSONObject(response.body?.string().orEmpty())
            val run = Regex("build-(\\d+)").matchEntire(json.optString("tag_name"))?.groupValues?.get(1)?.toInt() ?: return null
            val assets = json.optJSONArray("assets") ?: return null
            var apk = ""
            for (i in 0 until assets.length()) {
                val a = assets.getJSONObject(i)
                if (a.optString("name").endsWith(".apk")) apk = a.optString("browser_download_url")
            }
            if (apk.isEmpty()) null else Release(100 + run, json.optString("name", "build $run"), apk)
        }
    } catch (e: Exception) {
        null
    }

    /** Checks in the background and offers the update. [manual] also reports "up to date" and errors. */
    fun check(activity: Activity, manual: Boolean = false) {
        Thread {
            val release = latest()
            activity.runOnUiThread {
                if (activity.isFinishing) return@runOnUiThread
                when {
                    release == null -> if (manual) toast(activity, "Couldn't check for updates")
                    release.code <= BuildConfig.VERSION_CODE -> if (manual) toast(activity, "You have the latest version")
                    else -> MaterialAlertDialogBuilder(activity)
                        .setTitle("Update available")
                        .setMessage("${release.name} is ready. Download and install it now?")
                        .setPositiveButton("Update") { _, _ -> download(activity, release) }
                        .setNegativeButton("Later", null)
                        .show()
                }
            }
        }.start()
    }

    private fun download(activity: Activity, release: Release) {
        if (!activity.packageManager.canRequestPackageInstalls()) {
            toast(activity, "Allow SpaceJump to install apps, then tap Update again")
            activity.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${activity.packageName}")))
            return
        }
        toast(activity, "Downloading update…")
        Thread {
            try {
                val dir = File(activity.cacheDir, "updates").apply { mkdirs(); listFiles()?.forEach { it.delete() } }
                val file = File(dir, "SpaceJump-update.apk")
                http.newCall(Request.Builder().url(release.apkUrl).build()).execute().use { response ->
                    if (!response.isSuccessful) throw IllegalStateException("HTTP ${response.code}")
                    response.body!!.byteStream().use { input -> file.outputStream().use { input.copyTo(it) } }
                }
                val uri = FileProvider.getUriForFile(activity, "${activity.packageName}.updates", file)
                val install = Intent(Intent.ACTION_VIEW).apply {
                    setDataAndType(uri, "application/vnd.android.package-archive")
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
                }
                activity.runOnUiThread { activity.startActivity(install) }
            } catch (e: Exception) {
                activity.runOnUiThread { toast(activity, "Update download failed: ${e.message}") }
            }
        }.start()
    }

    private fun toast(activity: Activity, text: String) = Toast.makeText(activity, text, Toast.LENGTH_LONG).show()
}
