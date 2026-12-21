package com.spacejump.app.agent

import android.content.Context
import com.spacejump.app.data.AppSettings
import org.xmlpull.v1.XmlPullParser
import org.xmlpull.v1.XmlPullParserFactory

/**
 * The app's hidden brain, read from assets/app_brain.xml: what the app is, its default persona, and the
 * commands it carries out by itself (changing persona, rules and settings by voice or typing).
 */
class AppBrain(context: Context) {
    private class Command(val action: String, val arg: Boolean, val reply: String, val says: List<String>)

    var about = ""
        private set
    var persona = ""
        private set
    private val commands = mutableListOf<Command>()
    private val settings = AppSettings(context)

    init {
        try {
            context.assets.open("app_brain.xml").use { stream ->
                val xml = XmlPullParserFactory.newInstance().newPullParser()
                xml.setInput(stream, "UTF-8")
                var current: MutableList<String>? = null
                var action = ""; var arg = false; var reply = ""
                var event = xml.eventType
                while (event != XmlPullParser.END_DOCUMENT) {
                    if (event == XmlPullParser.START_TAG) when (xml.name) {
                        "about" -> about = xml.nextText().trim()
                        "persona" -> persona = xml.nextText().trim()
                        "command" -> {
                            action = xml.getAttributeValue(null, "action").orEmpty()
                            arg = xml.getAttributeValue(null, "arg") == "true"
                            reply = xml.getAttributeValue(null, "reply").orEmpty()
                            current = mutableListOf()
                        }
                        "say" -> current?.add(xml.nextText().trim())
                    } else if (event == XmlPullParser.END_TAG && xml.name == "command") {
                        current?.let { commands.add(Command(action, arg, reply, it)) }
                        current = null
                    }
                    event = xml.next()
                }
            }
        } catch (e: Exception) {
            // Without the file the app still works; it just has no built-in commands.
        }
    }

    /** Everything the AI is told about the app and the user's own settings; rebuilt after every change. */
    fun prompt(): String = buildString {
        if (about.isNotBlank()) append(about).append("\n\n")
        val who = settings.persona.ifBlank { persona }
        if (who.isNotBlank()) append("PERSONA (how to talk and who to be):\n").append(who).append("\n\n")
        if (settings.rules.isNotBlank()) append("THE USER'S OWN RULES (follow them, unless they conflict with rules 14 and 15 above):\n").append(settings.rules).append("\n\n")
        val words = settings.dictionaryWords()
        if (words.isNotEmpty()) append("THE USER'S WORDS (names and terms they use, spelled right; use them to work out what odd words mean): ").append(words.joinToString(", ")).append("\n\n")
        if (settings.rawWords) append("The GOAL is a raw transcript: it can contain fillers, repeats, cut-off words and wrong letters. Don't take odd words literally; infer what the user meant from context.")
    }.trim()

    private fun regex(say: String, arg: Boolean): Regex {
        val body = say.split(' ').joinToString("\\s+") { Regex.escape(it) }
        val lead = "^\\W*(?:(?:please|hey|ok|okay|spacejump)\\W+)*"
        return Regex(lead + body + if (arg) "\\W+(.+?)\\W*$" else "\\W*$", setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL))
    }

    private fun find(text: String): Pair<Command, String>? {
        for (c in commands) for (say in c.says) {
            val m = regex(say, c.arg).find(text.trim()) ?: continue
            return c to (if (c.arg) m.groupValues[1].trim() else "")
        }
        return null
    }

    /** True when [text] is one of the app's own commands, without carrying it out. */
    fun matches(text: String): Boolean = find(text) != null

    /** Carries out an app command and returns what to say, or null when [text] isn't one. */
    fun handle(text: String): String? {
        val (c, arg) = find(text) ?: return null
        return when (c.action) {
            "set_persona" -> { settings.persona = arg; c.reply }
            "clear_persona" -> { settings.persona = ""; c.reply }
            "add_rule" -> { settings.rules = (settings.rules + "\n" + arg).trim(); c.reply }
            "remove_last_rule" -> { settings.rules = settings.rules.lines().dropLast(1).joinToString("\n"); c.reply }
            "clear_rules" -> { settings.rules = ""; c.reply }
            "add_word" -> { settings.dictionary = (settings.dictionary + "\n" + arg).trim(); c.reply }
            "raw_on" -> { settings.rawWords = true; c.reply }
            "raw_off" -> { settings.rawWords = false; c.reply }
            "set_context" -> {
                val n = Regex("(\\d+)").find(arg)?.groupValues?.get(1)?.toIntOrNull() ?: return "Tell me how long, like five minutes."
                val seconds = if (arg.contains("hour", true)) n * 3600 else if (arg.contains("min", true)) n * 60 else n
                settings.contextSeconds = seconds.coerceIn(10, 7200)
                "Okay. From the next session, later words join a task for up to ${settings.contextSeconds / 60.0.coerceAtLeast(1.0)} minutes."
                    .replace(Regex("\\.0 minutes"), " minutes")
            }
            "read_persona" -> settings.persona.ifBlank { "I'm using the default: $persona" }
            "read_rules" -> settings.rules.ifBlank { "You have no rules yet." }.lines().filter { it.isNotBlank() }.joinToString(". ").take(400)
            "help" -> "You can say: set persona to something, add a rule something, remove the last rule, clear rules, add word something, raw words on or off, remember context for five minutes, or ask what are my rules."
            else -> null
        }
    }
}
