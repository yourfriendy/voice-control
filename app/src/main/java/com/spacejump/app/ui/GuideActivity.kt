package com.spacejump.app.ui

import android.Manifest
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import com.spacejump.app.data.SecretStore

/** Animated step-by-step guide to switching on everything SpaceJump needs. */
class GuideActivity : AppCompatActivity() {
    private class Step(val title: String, val body: String, val action: String)

    private val steps = listOf(
        Step("Turn on Accessibility", "This lets SpaceJump tap, type and scroll for you.\n\n1. Tap Open settings\n2. Choose SpaceJump under Installed apps\n3. Switch it on and confirm", "Open settings"),
        Step("Allow the microphone", "So SpaceJump can hear you.\n\nTap Allow, then choose While using the app.", "Allow microphone"),
        Step("Keep it alive", "Stops the phone from switching SpaceJump off to save battery.\n\nTap Allow on the prompt. On some phones also set Battery to No restrictions.", "Allow unrestricted battery"),
        Step("Add your OpenRouter key", "This is the brain. Create a free key at openrouter.ai/keys, then paste it in Settings under OpenRouter key.", "Open Settings"),
    )
    private var index = 0
    private lateinit var art: GuideArt
    private lateinit var title: TextView
    private lateinit var body: TextView
    private lateinit var chip: TextView
    private lateinit var primary: TextView
    private lateinit var dots: LinearLayout
    private lateinit var secrets: SecretStore

    private val askMic = registerForActivityResult(ActivityResultContracts.RequestPermission()) { render() }

    private fun dp(v: Int) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v.toFloat(), resources.displayMetrics).toInt()

    private fun done(i: Int) = when (i) {
        0 -> Setup.accessibilityOn()
        1 -> Setup.micAllowed(this)
        2 -> Setup.batteryFree(this)
        else -> Setup.keySaved(secrets)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        secrets = SecretStore(this)
        val root = FrameLayout(this)
        root.addView(AuroraView(this))
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(24), dp(20), dp(24), dp(24)) }
        val top = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        top.addView(TextView(this).apply {
            text = "‹"; textSize = 30f; setTextColor(Color.WHITE); gravity = Gravity.CENTER
            contentDescription = "Back"
            minimumWidth = dp(48); minimumHeight = dp(48)
            setOnClickListener { finish() }
        })
        top.addView(TextView(this).apply { text = "SETUP GUIDE"; textSize = 12f; letterSpacing = 0.14f; setTextColor(Color.parseColor("#A3A7C2")); typeface = UiFont.medium(this@GuideActivity) },
            LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        dots = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        top.addView(dots)
        top.addView(TextView(this).apply {
            text = "Skip"; textSize = 14f; gravity = Gravity.CENTER; setTextColor(Color.parseColor("#C3C6DD"))
            minimumWidth = dp(56); minimumHeight = dp(48); setPadding(dp(8), 0, 0, 0)
            setOnClickListener { finish() }
        })
        col.addView(top)
        art = GuideArt(this)
        col.addView(art, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(330)).apply { topMargin = dp(12) })
        chip = TextView(this).apply { textSize = 12f; setPadding(dp(12), dp(5), dp(12), dp(5)); typeface = UiFont.medium(this@GuideActivity) }
        col.addView(chip, LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(8) })
        title = TextView(this).apply { textSize = 26f; setTextColor(Color.WHITE); typeface = UiFont.semibold(this@GuideActivity) }
        col.addView(title, LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(10) })
        body = TextView(this).apply { textSize = 15f; setTextColor(Color.parseColor("#C3C6DD")); setLineSpacing(dp(3).toFloat(), 1f) }
        col.addView(body, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f).apply { topMargin = dp(8) })
        primary = TextView(this).apply {
            gravity = Gravity.CENTER; textSize = 16f; setTextColor(Color.parseColor("#0B0C1A")); typeface = UiFont.semibold(this@GuideActivity)
            setBackgroundResource(com.spacejump.app.R.drawable.bg_talk)
            setOnClickListener { act() }
        }
        col.addView(primary, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(56)))
        val nav = LinearLayout(this).apply { gravity = Gravity.CENTER }
        nav.addView(navText("Back") { go(index - 1) })
        nav.addView(navText("Next") { go(index + 1) })
        col.addView(nav, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(8) })
        root.addView(col)
        setContentView(root)
        index = (0..3).firstOrNull { !done(it) } ?: 0
    }

    private fun navText(label: String, onClick: () -> Unit) = TextView(this).apply {
        text = label; textSize = 14f; gravity = Gravity.CENTER; setTextColor(Color.parseColor("#A3A7C2")); setPadding(dp(28), 0, dp(28), 0); minimumHeight = dp(48)
        setOnClickListener { onClick() }
    }

    override fun onResume() {
        super.onResume()
        if (done(index)) (index + 1..3).firstOrNull { !done(it) }?.let { index = it }
        render()
    }

    private fun go(to: Int) {
        if (to !in steps.indices) return
        index = to
        body.animate().alpha(0f).setDuration(120).withEndAction { render(); body.animate().alpha(1f).setDuration(220).start() }.start()
    }

    private fun render() {
        val s = steps[index]
        art.step = index
        title.text = s.title
        body.text = s.body
        val ok = done(index)
        chip.text = if (ok) "✓  Done" else "To do"
        chip.setTextColor(if (ok) Color.parseColor("#B6F24A") else Color.parseColor("#FFD54F"))
        chip.background = android.graphics.drawable.GradientDrawable().apply { cornerRadius = dp(14).toFloat(); setColor(if (ok) Color.parseColor("#22B6F24A") else Color.parseColor("#22FFD54F")) }
        primary.text = if (ok) "Done, next" else s.action
        dots.removeAllViews()
        steps.indices.forEach { i ->
            dots.addView(View(this).apply {
                background = android.graphics.drawable.GradientDrawable().apply {
                    shape = android.graphics.drawable.GradientDrawable.OVAL
                    setColor(if (i == index) Color.WHITE else if (done(i)) Color.parseColor("#B6F24A") else Color.parseColor("#44FFFFFF"))
                }
            }, LinearLayout.LayoutParams(dp(if (i == index) 18 else 8), dp(8)).apply { marginStart = dp(6) })
        }
    }

    private fun act() {
        if (done(index)) { if (index < steps.lastIndex) go(index + 1) else finish(); return }
        when (index) {
            0 -> startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
            1 -> askMic.launch(Manifest.permission.RECORD_AUDIO)
            2 -> startActivity(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:$packageName")))
            else -> startActivity(Intent(this, SettingsActivity::class.java))
        }
    }
}
