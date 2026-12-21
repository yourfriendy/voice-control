package com.spacejump.app.speech

/** Something that listens to the user all session long. */
interface Ears {
    /** App names and command words worth expecting. */
    var bias: List<String>

    /** What SpaceJump is saying right now, or null when it is quiet. */
    var speaking: String?

    fun start()
    fun stop()
}
