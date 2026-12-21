package com.spacejump.app.service

import android.accessibilityservice.AccessibilityService
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.media.AudioManager
import android.os.SystemClock
import android.view.accessibility.AccessibilityEvent
import com.spacejump.app.R
import com.spacejump.app.agent.Pilot
import com.spacejump.app.agent.AgentStatus
import com.spacejump.app.agent.AppMatch
import com.spacejump.app.agent.Hearing
import com.spacejump.app.data.AppSettings
import com.spacejump.app.data.SecretStore
import com.spacejump.app.model.BackedUpPlanner
import com.spacejump.app.model.Brief
import com.spacejump.app.model.OpenRouterPlanner
import com.spacejump.app.phone.AccessibilityPhone
import com.spacejump.app.speech.Ears
import com.spacejump.app.speech.SpeechListener
import com.spacejump.app.speech.StreamListener
import com.spacejump.app.ui.MainActivity
import com.spacejump.app.ui.StatusOverlay
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * The accessibility service: it reads and drives the screen, draws the status pill, and while
 * a session runs, listens and hands what it hears to the agent loop.
 */
class SpaceJumpService : AccessibilityService() {

    companion object {
        @Volatile
        var instance: SpaceJumpService? = null
            private set

        private const val CHANNEL = "session"
        private const val NOTIFICATION_ID = 1
        private const val ACTION_STOP = "com.spacejump.app.STOP_SESSION"
        private const val IDLE_STOP_MS = 5 * 60_000L
        /** The banner warns this long before the idle stop. */
        private const val IDLE_WARN_MS = 30_000L
    }

    private var scope: CoroutineScope? = null
    private var pilot: Pilot? = null
    private var phone: AccessibilityPhone? = null
    private var speech: Ears? = null
    private var wakeLock: android.os.PowerManager.WakeLock? = null
    private var speaker: Speaker? = null
    private var knownApps: List<AppMatch.App> = emptyList()
    private var overlay: StatusOverlay? = null
    private var lastHeardAt = 0L

    private val stopReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            stopSession()
        }
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        SessionBus.serviceConnected.value = true
        registerReceiver(stopReceiver, IntentFilter(ACTION_STOP), Context.RECEIVER_NOT_EXPORTED)
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        phone?.noteEvent()
    }

    override fun onInterrupt() = Unit

    override fun onDestroy() {
        stopSession()
        try {
            unregisterReceiver(stopReceiver)
        } catch (e: IllegalArgumentException) {
            // It was never registered.
        }
        instance = null
        SessionBus.serviceConnected.value = false
        super.onDestroy()
    }

    /** Starts listening and acting. Returns a problem to show the user, or null when it started. */
    fun startSession(): String? {
        if (pilot != null) return null
        val key = SecretStore(this).openRouterKey
        if (key.isBlank()) return "Add your OpenRouter API key first"
        val settings = AppSettings(this)
        val main = OpenRouterPlanner(settings.primaryModel, key)
        val backupId = settings.fallbackModel
        val backup = if (backupId.isBlank() || backupId == settings.primaryModel) null else OpenRouterPlanner(backupId, key)

        Brief.extra = buildString {
            if (settings.persona.isNotBlank()) append("PERSONA (how to talk and who to be):\n").append(settings.persona).append("\n\n")
            if (settings.rules.isNotBlank()) append("THE USER'S OWN RULES (follow them, unless they conflict with rules 14 and 15 above):\n").append(settings.rules).append("\n\n")
            val words = settings.dictionaryWords()
            if (words.isNotEmpty()) append("THE USER'S WORDS (names and terms they use, spelled right; use them to work out what odd words mean): ").append(words.joinToString(", ")).append("\n\n")
            if (settings.rawWords) append("The GOAL is a raw transcript: it can contain fillers, repeats, cut-off words and wrong letters. Don't take odd words literally; infer what the user meant from context.")
        }.trim()
        startForegroundNotice()
        keepAwake()

        val sessionScope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
        scope = sessionScope
        val statusOverlay = StatusOverlay(this, onStop = { pilot?.stop() }, onCancel = { pilot?.cancelCountdown() })
        overlay = statusOverlay
        statusOverlay.show()

        val voice = Speaker(this, settings.language, onSpeaking = { text -> speech?.speaking = text })
        speaker = voice

        val hands = AccessibilityPhone(this)
        phone = hands
        val planner = BackedUpPlanner(main, backup, note = { SessionBus.add(it) })
        val agent = Pilot(
            phone = hands,
            planner = planner,
            scope = sessionScope,
            onStatus = { status ->
                SessionBus.status.value = status
                statusOverlay.update(status)
            },
            log = { SessionBus.add(it) },
            selfPkg = packageName,
            onStep = { what, detail -> SessionBus.step(what, detail) },
            speak = { text -> voice.say(text) },
            amendWindowMs = settings.contextSeconds * 1000L,
            onEndSession = { android.os.Handler(mainLooper).post { SessionBus.add("Stopped by your voice command"); stopSession() } },
        )
        pilot = agent

        var fallbackHook: () -> Unit = {}
        val ears: (Boolean) -> Ears = { stream ->
            if (stream) StreamListener(
            context = this,
            language = settings.language,
            onPartial = { text ->
                lastHeardAt = SystemClock.elapsedRealtime()
                SessionBus.heard.value = text
                statusOverlay.updateHeard(text)
                agent.onHeard(text, final = false)
            },
            onFinal = { text, others ->
                if (text.isNotEmpty()) {
                    SessionBus.heard.value = text
                    statusOverlay.updateHeard(text)
                }
                agent.onHeard(text, final = true, alsoHeard = others)
            },
            onProblem = { problem ->
                SessionBus.add(problem)
                statusOverlay.update(AgentStatus(com.spacejump.app.agent.Phase.ERROR, "Speech", problem))
            },
            onNote = { note -> SessionBus.add(note) },
            choose = { guesses -> Hearing.pick(guesses, knownApps) },
            onBargeIn = {
                voice.quiet()
                SessionBus.add("You spoke over me, so I stopped talking")
            },
            onVoice = {
                // While a video or music plays, its own sound would pause the work: wait for words instead.
                val audio = getSystemService(AudioManager::class.java)
                if (audio?.isMusicActive != true) agent.onVoice()
            },
            apiKey = key,
            raw = settings.rawWords,
            onFallback = { fallbackHook() },
            ) else SpeechListener(
            context = this,
            language = settings.language,
            onPartial = { text ->
                lastHeardAt = SystemClock.elapsedRealtime()
                SessionBus.heard.value = text
                statusOverlay.updateHeard(text)
                agent.onHeard(text, final = false)
            },
            onFinal = { text, others ->
                if (text.isNotEmpty()) {
                    SessionBus.heard.value = text
                    statusOverlay.updateHeard(text)
                }
                agent.onHeard(text, final = true, alsoHeard = others)
            },
            onProblem = { problem ->
                SessionBus.add(problem)
                statusOverlay.update(AgentStatus(com.spacejump.app.agent.Phase.ERROR, "Speech", problem))
            },
            onNote = { note -> SessionBus.add(note) },
            choose = { guesses -> Hearing.pick(guesses, knownApps) },
            onBargeIn = {
                voice.quiet()
                SessionBus.add("You spoke over me, so I stopped talking")
            },
            onVoice = {
                // While a video or music plays, its own sound would pause the work: wait for words instead.
                val audio = getSystemService(AudioManager::class.java)
                if (audio?.isMusicActive != true) agent.onVoice()
            },
            )
        }
        var listener: Ears = ears(true)
        fallbackHook = {
            val builtIn = ears(false)
            builtIn.bias = listener.bias
            listener = builtIn
            speech = builtIn
            builtIn.start()
        }
        speech = listener
        listener.start()
        sessionScope.launch {
            knownApps = hands.installedApps()
            listener.bias = settings.dictionaryWords() + Hearing.biasing(knownApps)
        }

        SessionBus.timeline.value = emptyList()
        lastHeardAt = SystemClock.elapsedRealtime()
        sessionScope.launch { planner.warm() }
        sessionScope.launch {
            var warned = false
            while (true) {
                delay(5_000)
                // Time spent on a task doesn't count as quiet time.
                if (agent.busy) lastHeardAt = SystemClock.elapsedRealtime()
                val quiet = SystemClock.elapsedRealtime() - lastHeardAt
                if (quiet > IDLE_STOP_MS) {
                    SessionBus.add("No speech for 5 minutes, so the session stopped")
                    stopSession()
                    break
                }
                if (quiet > IDLE_STOP_MS - IDLE_WARN_MS) {
                    if (!warned) {
                        warned = true
                        statusOverlay.update(
                            AgentStatus(com.spacejump.app.agent.Phase.LISTENING, "Still listening?", "I'll stop in 30 seconds if I hear nothing")
                        )
                    }
                } else if (warned) {
                    warned = false
                    statusOverlay.update(SessionBus.status.value)
                }
            }
        }

        voice.say("I'm listening.")
        SessionBus.running.value = true
        SessionBus.add("Session started with ${main.name}" + (backup?.let { ", backup ${it.name}" } ?: ""))
        return null
    }

    /** Keeps the processor awake while a session runs, so the phone doesn't stop the microphone. */
    @android.annotation.SuppressLint("WakelockTimeout")
    private fun keepAwake() {
        val power = getSystemService(android.os.PowerManager::class.java) ?: return
        wakeLock = power.newWakeLock(android.os.PowerManager.PARTIAL_WAKE_LOCK, "spacejump:listening").also { it.acquire() }
    }

    fun stopSession() {
        if (pilot == null) return
        speech?.stop()
        speech = null
        wakeLock?.let { if (it.isHeld) it.release() }
        wakeLock = null
        speaker?.shutdown()
        speaker = null
        pilot?.shutdown()
        pilot = null
        phone = null
        scope?.cancel()
        scope = null
        overlay?.hide()
        overlay = null
        stopForeground(STOP_FOREGROUND_REMOVE)
        SessionBus.running.value = false
        SessionBus.status.value = AgentStatus.idle
        SessionBus.heard.value = ""
        SessionBus.add("Session stopped")
    }

    private fun startForegroundNotice() {
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(
            NotificationChannel(CHANNEL, getString(R.string.channel_name), NotificationManager.IMPORTANCE_LOW)
        )
        val open = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE
        )
        val stop = PendingIntent.getBroadcast(
            this, 1, Intent(ACTION_STOP).setPackage(packageName), PendingIntent.FLAG_IMMUTABLE
        )
        val notification = Notification.Builder(this, CHANNEL)
            .setSmallIcon(R.drawable.ic_stat_spacejump)
            .setContentTitle(getString(R.string.app_name))
            .setContentText(getString(R.string.notification_text))
            .setContentIntent(open)
            .setOngoing(true)
            .addAction(Notification.Action.Builder(null, "Stop", stop).build())
            .build()
        try {
            startForeground(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE)
        } catch (e: Exception) {
            SessionBus.add("Couldn't show the session notification: ${e.message}")
        }
    }
}
