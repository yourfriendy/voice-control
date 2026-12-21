package com.spacejump.app.ui

import android.Manifest
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.text.InputType
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageButton
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import com.spacejump.app.BuildConfig
import com.spacejump.app.R
import com.spacejump.app.data.AppSettings
import com.spacejump.app.data.SecretStore
import com.spacejump.app.service.SessionBus

class SettingsActivity : AppCompatActivity() {

    private lateinit var settings: AppSettings
    private lateinit var secrets: SecretStore
    private lateinit var setupRows: LinearLayout
    private lateinit var modelRows: LinearLayout
    private lateinit var helpRows: LinearLayout

    private val askMic = registerForActivityResult(ActivityResultContracts.RequestPermission()) { render() }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_settings)
        settings = AppSettings(this)
        secrets = SecretStore(this)
        setupRows = findViewById(R.id.setup_rows)
        modelRows = findViewById(R.id.model_rows)
        helpRows = findViewById(R.id.help_rows)
        findViewById<ImageButton>(R.id.back).setOnClickListener { finish() }
        findViewById<TextView>(R.id.version).text = "SpaceJump ${BuildConfig.VERSION_NAME}"
    }

    override fun onResume() {
        super.onResume()
        render()
    }

    private fun render() {
        setupRows.removeAllViews()
        setupRows.addView(row("Setup guide", "Animated, step by step") { startActivity(Intent(this, GuideActivity::class.java)) })
        val accessibility = Setup.accessibilityOn()
        val mic = Setup.micAllowed(this)
        val key = secrets.openRouterKey
        setupRows.addView(row("Accessibility", if (accessibility) "On" else "Turn on", done = accessibility) {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        })
        setupRows.addView(row("Microphone", if (mic) "Allowed" else "Allow", done = mic) {
            if (mic) openAppSettings() else askMic.launch(Manifest.permission.RECORD_AUDIO)
        })
        val battery = Setup.batteryFree(this)
        setupRows.addView(row("Battery", if (battery) "Unrestricted" else "Allow", done = battery) {
            if (battery) {
                startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
            } else {
                startActivity(
                    Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:$packageName"))
                )
            }
        })
        setupRows.addView(row("OpenRouter key", if (key.isBlank()) "Add" else "Saved · sk-or-…${key.takeLast(4)}", done = key.isNotBlank()) {
            editKey()
        })

        modelRows.removeAllViews()
        modelRows.addView(row("Main", Names.model(settings.primaryModel)) { pickModel(main = true) })
        modelRows.addView(row("Backup", Names.model(settings.fallbackModel)) { pickModel(main = false) })
        val words = settings.dictionaryWords()
        modelRows.addView(row("My words", if (words.isEmpty()) "Add names it mishears" else "${words.size} saved") { editWords() })
        modelRows.addView(row("Persona & rules", if (settings.persona.isBlank() && settings.rules.isBlank()) "Tell it who to be" else "Set") { editRules() })
        modelRows.addView(row("Raw words", if (settings.rawWords) "On: AI gets what you said, slips and all" else "Off: cleaned up first") {
            settings.rawWords = !settings.rawWords
            render()
        })
        modelRows.addView(row("Remember context", Names.seconds(settings.contextSeconds)) { pickContext() })
        modelRows.addView(row("Speech language", Names.language(settings.language)) { pickLanguage() })

        listOf(setupRows, modelRows).forEach { g ->
            for (i in 0 until g.childCount) g.getChildAt(i).apply {
                alpha = 0f; translationY = 18f
                animate().alpha(1f).translationY(0f).setStartDelay(i * 45L).setDuration(380).start()
            }
        }
        helpRows.removeAllViews()
        helpRows.addView(row("App updates", "Version ${com.spacejump.app.BuildConfig.VERSION_NAME}") {
            com.spacejump.app.update.Updater.check(this, manual = true)
        })
        helpRows.addView(row("Session log", "For bug reports") { showLog() })
        helpRows.addView(row("Report a problem", "GitHub") {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://github.com/ManiraM-1/spacejump/issues/new/choose")))
        })
    }

    private fun dp(v: Int) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v.toFloat(), resources.displayMetrics).toInt()

    private fun row(title: String, value: String, done: Boolean? = null, onClick: () -> Unit): View {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            background = ContextCompat.getDrawable(this@SettingsActivity, R.drawable.bg_row)
            minimumHeight = dp(58)
            setPadding(dp(16), dp(10), dp(16), dp(10))
            isClickable = true
            isFocusable = true
            setOnClickListener { onClick() }
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
                .apply { bottomMargin = dp(8) }
        }
        if (done != null) {
            val badge = FrameLayout(this).apply {
                background = ContextCompat.getDrawable(this@SettingsActivity, if (done) R.drawable.bg_check else R.drawable.bg_todo)
                layoutParams = LinearLayout.LayoutParams(dp(24), dp(24)).apply { marginEnd = dp(14) }
            }
            if (done) badge.addView(ImageView(this).apply { setImageResource(R.drawable.ic_check) })
            row.addView(badge)
        }
        row.addView(TextView(this).apply {
            text = title
            setTextAppearance(R.style.RowTitle)
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        })
        row.addView(TextView(this).apply {
            text = value
            setTextAppearance(R.style.RowValue)
            if (done == false) setTextColor(ContextCompat.getColor(this@SettingsActivity, R.color.amber))
        })
        row.addView(ImageView(this).apply {
            setImageResource(R.drawable.ic_chevron)
            layoutParams = LinearLayout.LayoutParams(dp(16), dp(16)).apply { marginStart = dp(10) }
        })
        return row
    }

    private fun input(hint: String, password: Boolean): EditText = EditText(this).apply {
        this.hint = hint
        isSingleLine = true
        inputType = InputType.TYPE_CLASS_TEXT or (if (password) InputType.TYPE_TEXT_VARIATION_PASSWORD else 0)
    }

    private fun padded(view: View): View = FrameLayout(this).apply {
        setPadding(dp(24), dp(8), dp(24), 0)
        addView(view)
    }

    private fun editWords() {
        val field = input("One per line, e.g. Adithya, Zerodha, Sahaj", password = false).apply {
            isSingleLine = false
            minLines = 5
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
            setText(settings.dictionary)
        }
        MaterialAlertDialogBuilder(this)
            .setTitle("My words")
            .setMessage("Names, apps and tricky words. They're used to spell what you say; they're never added when you didn't say them.")
            .setView(padded(field))
            .setPositiveButton("Save") { _, _ ->
                settings.dictionary = field.text.toString()
                render()
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun editRules() {
        val persona = input("Persona, e.g. calm, short answers, call me Boss", password = false).apply {
            isSingleLine = false; minLines = 2
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
            setText(settings.persona)
        }
        val rules = input("Rules, one per line, e.g. always ask before sending", password = false).apply {
            isSingleLine = false; minLines = 4
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
            setText(settings.rules)
        }
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(persona)
            addView(rules)
        }
        MaterialAlertDialogBuilder(this)
            .setTitle("Persona & rules")
            .setMessage("The AI reads these before every task. Safety rules (no passwords, no PINs) always win.")
            .setView(padded(box))
            .setPositiveButton("Save") { _, _ ->
                settings.persona = persona.text.toString()
                settings.rules = rules.text.toString()
                render()
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun pickContext() {
        val options = listOf(30, 120, 600, 3600)
        MaterialAlertDialogBuilder(this)
            .setTitle("Remember context")
            .setMessage("Words you say within this time after a task join that task, so you can add details later.")
            .setItems(options.map { Names.seconds(it) }.toTypedArray()) { _, i ->
                settings.contextSeconds = options[i]
                render()
            }
            .show()
    }

    private fun editKey() {
        val field = input("sk-or-…", password = true)
        MaterialAlertDialogBuilder(this)
            .setTitle("OpenRouter key")
            .setMessage("Create one at openrouter.ai/keys. It's stored encrypted on this phone.")
            .setView(padded(field))
            .setPositiveButton("Save") { _, _ ->
                val value = field.text.toString().trim()
                if (value.isNotEmpty()) {
                    secrets.openRouterKey = value
                    toast("Key saved")
                }
                render()
            }
            .setNeutralButton("Remove") { _, _ ->
                secrets.openRouterKey = ""
                render()
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun pickModel(main: Boolean) {
        val ids = Names.modelIds + (if (main) emptyList() else listOf(""))
        val labels = ids.map { Names.model(it) } + "Custom model ID…"
        val current = if (main) settings.primaryModel else settings.fallbackModel
        MaterialAlertDialogBuilder(this)
            .setTitle(if (main) "Main model" else "Backup model")
            .setSingleChoiceItems(labels.toTypedArray(), ids.indexOf(current)) { dialog, which ->
                dialog.dismiss()
                if (which == ids.size) {
                    customModel(main)
                } else {
                    if (main) settings.primaryModel = ids[which] else settings.fallbackModel = ids[which]
                    render()
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun customModel(main: Boolean) {
        val field = input("provider/model-name", password = false)
        MaterialAlertDialogBuilder(this)
            .setTitle("OpenRouter model ID")
            .setMessage("Any model on openrouter.ai/models that accepts images.")
            .setView(padded(field))
            .setPositiveButton("Save") { _, _ ->
                val id = field.text.toString().trim()
                if (id.contains('/')) {
                    if (main) settings.primaryModel = id else settings.fallbackModel = id
                    render()
                } else {
                    toast("Model IDs look like provider/model-name")
                }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun pickLanguage() {
        val codes = Names.languages.keys.toList()
        val labels = Names.languages.values.toTypedArray()
        MaterialAlertDialogBuilder(this)
            .setTitle("Speech language")
            .setSingleChoiceItems(labels, codes.indexOf(settings.language).coerceAtLeast(0)) { dialog, which ->
                settings.language = codes[which]
                dialog.dismiss()
                render()
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun showLog() {
        val text = SessionBus.log.value.joinToString("\n").ifEmpty { "Nothing yet. Start a session first." }
        val view = TextView(this).apply {
            this.text = text
            setTextIsSelectable(true)
            textSize = 12f
            typeface = android.graphics.Typeface.MONOSPACE
            setTextColor(ContextCompat.getColor(this@SettingsActivity, R.color.text_secondary))
            setPadding(dp(24), dp(8), dp(24), dp(8))
        }
        MaterialAlertDialogBuilder(this)
            .setTitle("Session log")
            .setView(ScrollView(this).apply { addView(view) })
            .setPositiveButton("Copy") { _, _ ->
                getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("SpaceJump log", text))
                toast("Copied")
            }
            .setNegativeButton("Close", null)
            .show()
    }

    private fun openAppSettings() {
        startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
    }

    private fun toast(text: String) = Toast.makeText(this, text, Toast.LENGTH_SHORT).show()
}
