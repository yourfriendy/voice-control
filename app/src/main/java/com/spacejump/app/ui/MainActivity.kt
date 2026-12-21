package com.spacejump.app.ui

import android.Manifest
import android.content.Intent
import android.graphics.Color
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import com.spacejump.app.R
import com.spacejump.app.agent.Phase
import com.spacejump.app.data.AppSettings
import com.spacejump.app.data.SecretStore
import com.spacejump.app.service.SessionBus
import com.spacejump.app.service.SpaceJumpService
import kotlinx.coroutines.launch

class MainActivity : AppCompatActivity() {

    private lateinit var settings: AppSettings
    private lateinit var secrets: SecretStore

    private lateinit var idleGroup: View
    private lateinit var liveGroup: View
    private lateinit var tipsGroup: View
    private lateinit var setupCard: View
    private lateinit var setupTitle: TextView
    private lateinit var setupDetail: TextView
    private lateinit var statusLabel: TextView
    private lateinit var statusDetail: TextView
    private lateinit var timeline: LinearLayout
    private lateinit var timelineEmpty: View
    private lateinit var talk: TextView
    private lateinit var orb: OrbView
    private lateinit var typeInput: android.widget.EditText
    private lateinit var modelsLine: TextView

    private val askMic = registerForActivityResult(ActivityResultContracts.RequestPermission()) { refresh() }
    private val askNotifications = registerForActivityResult(ActivityResultContracts.RequestPermission()) { start() }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        settings = AppSettings(this)
        secrets = SecretStore(this)

        idleGroup = findViewById(R.id.idle_group)
        liveGroup = findViewById(R.id.live_group)
        tipsGroup = findViewById(R.id.tips_group)
        setupCard = findViewById(R.id.setup_card)
        setupTitle = findViewById(R.id.setup_title)
        setupDetail = findViewById(R.id.setup_detail)
        statusLabel = findViewById(R.id.status_label)
        statusDetail = findViewById(R.id.status_detail)
        timeline = findViewById(R.id.timeline)
        timelineEmpty = findViewById(R.id.timeline_empty)
        talk = findViewById(R.id.talk)
        orb = findViewById(R.id.orb)
        typeInput = findViewById(R.id.type_input)
        modelsLine = findViewById(R.id.models_line)

        findViewById<ImageButton>(R.id.settings).setOnClickListener { openSettings() }
        setupCard.setOnClickListener { startActivity(Intent(this, GuideActivity::class.java)) }
        findViewById<ImageButton>(R.id.guide).setOnClickListener { startActivity(Intent(this, GuideActivity::class.java)) }
        talk.setOnClickListener { onTalk() }
        talk.setOnTouchListener { v, e ->
            when (e.action) {
                android.view.MotionEvent.ACTION_DOWN -> v.performHapticFeedback(android.view.HapticFeedbackConstants.CONTEXT_CLICK).let { v.animate().scaleX(0.92f).scaleY(0.92f).setDuration(120).start() }
                android.view.MotionEvent.ACTION_UP, android.view.MotionEvent.ACTION_CANCEL -> v.animate().scaleX(1f).scaleY(1f).setDuration(220).start()
            }
            false
        }
        findViewById<View>(R.id.type_send).setOnClickListener { sendTyped() }
        listOf(R.id.tip1, R.id.tip2, R.id.tip3).forEach { id ->
            findViewById<TextView>(id).setOnClickListener { tip ->
                typeInput.setText((tip as TextView).text)
                typeInput.setSelection(typeInput.text.length)
                typeInput.requestFocus()
            }
        }
        typeInput.setOnEditorActionListener { _, _, _ -> sendTyped(); true }
        revealIn(findViewById(R.id.content))
        findViewById<TextView>(R.id.headline).let { h ->
            h.post {
                h.paint.shader = android.graphics.LinearGradient(0f, 0f, h.width * 0.9f, h.textSize * 2f,
                    intArrayOf(Color.WHITE, Color.parseColor("#B6F24A"), Color.parseColor("#4DE1D2")), floatArrayOf(0f, 0.55f, 1f), android.graphics.Shader.TileMode.CLAMP)
                h.invalidate()
            }
        }

        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                launch {
                    SessionBus.running.collect { on ->
                        refresh()
                        if (on) pendingTyped?.let { text ->
                            pendingTyped = null
                            SpaceJumpService.instance?.typeCommand(text)
                        }
                    }
                }
                launch { SessionBus.serviceConnected.collect { refresh() } }
                launch {
                    SessionBus.status.collect { s ->
                        statusLabel.text = if (s.countdown != null) "${s.label} in ${s.countdown}" else s.label
                        statusDetail.text = s.detail
                        statusDetail.visibility = if (s.detail.isEmpty()) View.GONE else View.VISIBLE
                        if (SessionBus.running.value) orb.state = when (s.phase) {
                            Phase.LISTENING -> OrbView.State.LISTENING
                            Phase.THINKING -> OrbView.State.THINKING
                            Phase.ACTING, Phase.CONFIRMING -> OrbView.State.ACTING
                            Phase.DONE -> OrbView.State.DONE
                            Phase.ERROR -> OrbView.State.ERROR
                            else -> OrbView.State.LISTENING
                        }
                        statusLabel.setTextColor(
                            ContextCompat.getColor(
                                this@MainActivity,
                                when (s.phase) {
                                    Phase.ERROR -> R.color.error
                                    Phase.CONFIRMING -> R.color.amber
                                    else -> R.color.text_primary
                                }
                            )
                        )
                    }
                }
                launch { SessionBus.timeline.collect { renderTimeline(it) } }
                launch { SessionBus.level.collect { orb.level = if (SessionBus.running.value) it else 0f } }
                launch {
                    val bubble = findViewById<TextView>(R.id.heard_bubble)
                    SessionBus.heard.collect { text ->
                        if (text.isBlank() || !SessionBus.running.value) {
                            bubble.visibility = View.GONE
                        } else {
                            bubble.text = "\u201C" + text + "\u201D"
                            if (bubble.visibility != View.VISIBLE) {
                                bubble.alpha = 0f; bubble.scaleX = 0.92f; bubble.scaleY = 0.92f
                                bubble.visibility = View.VISIBLE
                                bubble.animate().alpha(1f).scaleX(1f).scaleY(1f).setDuration(320)
                                    .setInterpolator(android.view.animation.OvershootInterpolator(1.2f)).start()
                            }
                        }
                    }
                }
            }
        }
    }

    private var checkedForUpdate = false
    private var pendingTyped: String? = null
    private var startInBackground = true

    override fun onResume() {
        super.onResume()
        if (!checkedForUpdate) {
            checkedForUpdate = true
            com.spacejump.app.update.Updater.check(this)
        }
        refresh()
    }

    private fun sendTyped() {
        val text = typeInput.text.toString().trim()
        if (text.isEmpty()) return
        typeInput.setText("")
        val service = SpaceJumpService.instance
        if (SessionBus.running.value && service != null) {
            service.typeCommand(text)
        } else {
            pendingTyped = text
            startInBackground = false
            onTalk()
        }
    }

    /** Fades and lifts each section in, one after another. */
    private fun revealIn(content: View) {
        val group = content as? LinearLayout ?: return
        if (!Motion.on(this)) return
        for (i in 0 until group.childCount) {
            val child = group.getChildAt(i)
            child.alpha = 0f
            child.translationY = dp(22).toFloat()
            child.animate().alpha(1f).translationY(0f).setStartDelay(80L + i * 90L).setDuration(520)
                .setInterpolator(android.view.animation.DecelerateInterpolator(1.6f)).start()
        }
    }

    private fun openSettings() = startActivity(Intent(this, SettingsActivity::class.java))

    private fun onTalk() {
        if (SessionBus.running.value) {
            SpaceJumpService.instance?.stopSession()
            return
        }
        val missing = Setup.missing(this, secrets)
        if (missing.isNotEmpty()) {
            Toast.makeText(this, "Finish setup first: ${missing.first()}", Toast.LENGTH_SHORT).show()
            openSettings()
            return
        }
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            askNotifications.launch(Manifest.permission.POST_NOTIFICATIONS)
            return
        }
        start()
    }

    private fun start() {
        val service = SpaceJumpService.instance ?: return openSettings()
        val problem = service.startSession()
        if (problem != null) {
            Toast.makeText(this, problem, Toast.LENGTH_LONG).show()
        } else {
            if (startInBackground) moveTaskToBack(true)
            startInBackground = true
        }
        refresh()
    }

    private fun refresh() {
        if (!::talk.isInitialized) return
        val running = SessionBus.running.value
        val missing = Setup.missing(this, secrets)

        idleGroup.visibility = if (running) View.GONE else View.VISIBLE
        liveGroup.visibility = if (running) View.VISIBLE else View.GONE
        tipsGroup.visibility = if (running) View.GONE else View.VISIBLE
        if (!running) orb.state = OrbView.State.IDLE else if (orb.state == OrbView.State.IDLE) orb.state = OrbView.State.LISTENING

        talk.text = if (running) "Stop" else "Talk"
        talk.setBackgroundResource(if (running) R.drawable.bg_talk_stop else R.drawable.bg_talk)
        talk.setTextColor(ContextCompat.getColor(this, if (running) R.color.stop_text else R.color.bg))

        if (missing.isEmpty() || running) {
            setupCard.visibility = View.GONE
        } else {
            setupCard.visibility = View.VISIBLE
            setupTitle.text = "Finish setup · ${Setup.TOTAL - missing.size} of ${Setup.TOTAL} done"
            setupDetail.text = "Next: ${missing.first()}"
            findViewById<android.widget.ProgressBar>(R.id.setup_progress).setProgress(Setup.TOTAL - missing.size, true)
        }

        if (!running) {
            statusLabel.setTextColor(ContextCompat.getColor(this, R.color.text_primary))
            statusLabel.text = if (missing.isEmpty()) "Ready" else "Almost ready"
            statusDetail.text = if (missing.isEmpty()) "Tap Talk, or type below" else "Finish setup to begin"
            statusDetail.visibility = View.VISIBLE
        }

        val backup = settings.fallbackModel
        modelsLine.text = Names.model(settings.primaryModel) +
            if (backup.isNotBlank() && backup != settings.primaryModel) "  ·  backup ${Names.model(backup)}" else ""
    }

    private fun renderTimeline(steps: List<Pair<String, String>>) {
        timeline.removeAllViews()
        timelineEmpty.visibility = if (steps.isEmpty()) View.VISIBLE else View.GONE
        steps.takeLast(8).forEachIndexed { i, (what, detail) ->
            val last = i == steps.takeLast(8).size - 1
            timeline.addView(stepRow(what, detail, last))
        }
    }

    private fun dp(v: Int) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v.toFloat(), resources.displayMetrics).toInt()

    private fun stepRow(what: String, detail: String, last: Boolean): View {
        val color = when (what) {
            "Heard" -> R.color.text_muted
            "Problem", "Refused" -> R.color.error
            "Your turn" -> R.color.amber
            "Done", "Answered" -> R.color.text_primary
            else -> R.color.lime
        }
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
        }
        val rail = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            layoutParams = LinearLayout.LayoutParams(dp(14), LinearLayout.LayoutParams.MATCH_PARENT)
        }
        rail.addView(View(this).apply {
            background = ContextCompat.getDrawable(this@MainActivity, R.drawable.bg_voice)?.mutate()
            backgroundTintList = ContextCompat.getColorStateList(this@MainActivity, color)
            layoutParams = LinearLayout.LayoutParams(dp(8), dp(8)).apply { topMargin = dp(6) }
        })
        if (!last) {
            rail.addView(View(this).apply {
                setBackgroundColor(ContextCompat.getColor(this@MainActivity, R.color.surface_line))
                layoutParams = LinearLayout.LayoutParams(dp(2), 0, 1f).apply { topMargin = dp(4) }
            })
        }
        val texts = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginStart = dp(12) }
            setPadding(0, 0, 0, dp(18))
        }
        texts.addView(TextView(this).apply {
            text = what
            setTextColor(ContextCompat.getColor(this@MainActivity, R.color.text_primary))
            textSize = 14f
            typeface = UiFont.medium(this@MainActivity)
            layoutParams = LinearLayout.LayoutParams(dp(92), LinearLayout.LayoutParams.WRAP_CONTENT)
        })
        texts.addView(TextView(this).apply {
            text = detail
            setTextColor(ContextCompat.getColor(this@MainActivity, R.color.text_secondary))
            textSize = 14f
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        })
        row.addView(rail)
        row.addView(texts)
        return row
    }
}
