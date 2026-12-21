package com.spacejump.app.agent

enum class QuickCommand {
    STOP, HOME, BACK, SCROLL_DOWN, SCROLL_UP, CLOSE_ALL, CLOSE_APP, WAIT, RESUME, NO, QUIET, TALK, STOP_SESSION, CLEAR, REPEAT;

    companion object {
        private val fillers = setOf("please", "hey", "ok", "okay", "now", "just", "um", "uh", "spacejump", "bro")
        private val phrases = mapOf(
            STOP to setOf("stop", "stop it", "cancel", "cancel that", "never mind", "nevermind", "abort", "enough"),
            HOME to setOf("home", "go home", "home screen", "go to home", "go to the home screen"),
            BACK to setOf("back", "go back"),
            SCROLL_DOWN to setOf("scroll down", "scroll", "down"),
            SCROLL_UP to setOf("scroll up", "up"),
            CLOSE_ALL to setOf(
                "close everything", "close all", "close all apps", "close all the apps", "close the apps",
                "clear everything", "clear all", "clear all apps", "clear all the apps", "close all windows",
            ),
            CLOSE_APP to setOf(
                "close it", "close this", "close this app", "close the app", "close app", "close that", "close that app",
                "exit", "exit the app", "exit this app", "quit", "quit the app", "quit this app",
            ),
            WAIT to setOf(
                "wait", "wait a sec", "wait a second", "wait a minute", "wait a moment", "hold on", "hold on a sec",
                "hold on a second", "one second", "one sec", "a second", "hang on", "give me a second",
            ),
            QUIET to setOf(
                "be quiet", "stop talking", "don't talk", "don t talk", "quiet", "silence", "mute", "shut up",
                "stop speaking", "no voice", "talk less",
            ),
            TALK to setOf(
                "talk to me", "speak", "speak up", "talk", "start talking", "unmute", "talk back", "speak to me",
                "voice on",
            ),
            STOP_SESSION to setOf(
                "shut down", "shutdown", "go to sleep", "goodbye", "good bye", "bye", "bye bye", "good night", "turn off",
                "i m done", "i am done", "that s all", "that is all", "end", "quit listening",
            ),
            CLEAR to setOf(
                "forget that", "forget it", "forget everything", "start over", "start again", "new topic", "new task",
                "reset", "clear context", "clear the context", "fresh start",
            ),
            REPEAT to setOf(
                "say that again", "repeat that", "repeat", "say again", "what did you say", "come again", "pardon", "say it again",
            ),
            RESUME to setOf("go on", "carry on", "continue", "keep going", "go ahead", "resume"),
            NO to setOf("no", "no no", "not that", "not this", "wrong", "that's wrong", "that s wrong", "that is wrong", "nope"),
        )

        fun match(utterance: String): QuickCommand? {
            val kept = Words.of(utterance).filter { it !in fillers }
            val collapsed = kept.filterIndexed { i, w -> i == 0 || kept[i - 1] != w }.joinToString(" ")
            if (collapsed.isEmpty()) return null
            val ws = collapsed.split(' ').toSet()
            val enders = setOf("stop", "end", "quit", "exit", "terminate", "kill", "disable", "close", "turn", "shut")
            val selves = setOf("yourself", "session", "listening", "assistant", "voice", "control")
            if (ws.any { it in enders } && ws.any { it in selves } && ws.size <= 5) return STOP_SESSION
            return phrases.entries.firstOrNull { collapsed in it.value }?.key
        }
    }
}
