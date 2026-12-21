package com.spacejump.app.data

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import com.spacejump.app.model.Models
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** The OpenRouter key, encrypted with a key that never leaves the phone's Android Keystore. */
class SecretStore(context: Context) {
    private val prefs = context.getSharedPreferences("secrets", Context.MODE_PRIVATE)

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(
            KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .build()
        )
        return generator.generateKey()
    }

    var openRouterKey: String
        get() {
            val stored = prefs.getString(OPENROUTER, null) ?: return ""
            return try {
                val bytes = Base64.decode(stored, Base64.NO_WRAP)
                val cipher = Cipher.getInstance(TRANSFORMATION)
                cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, bytes, 0, 12))
                String(cipher.doFinal(bytes, 12, bytes.size - 12), Charsets.UTF_8)
            } catch (e: Exception) {
                ""
            }
        }
        set(value) {
            if (value.isBlank()) {
                prefs.edit().remove(OPENROUTER).apply()
                return
            }
            val cipher = Cipher.getInstance(TRANSFORMATION)
            cipher.init(Cipher.ENCRYPT_MODE, key())
            val sealed = cipher.iv + cipher.doFinal(value.trim().toByteArray(Charsets.UTF_8))
            prefs.edit().putString(OPENROUTER, Base64.encodeToString(sealed, Base64.NO_WRAP)).apply()
        }

    companion object {
        private const val ALIAS = "spacejump_secrets"
        private const val OPENROUTER = "openrouter"
        private const val TRANSFORMATION = "AES/GCM/NoPadding"
    }
}

class AppSettings(context: Context) {
    private val prefs = context.getSharedPreferences("settings", Context.MODE_PRIVATE)

    var primaryModel: String
        get() = prefs.getString("model_main", Models.DEFAULT_MAIN) ?: Models.DEFAULT_MAIN
        set(value) = prefs.edit().putString("model_main", value.trim()).apply()

    var fallbackModel: String
        get() = prefs.getString("model_backup", Models.DEFAULT_BACKUP) ?: Models.DEFAULT_BACKUP
        set(value) = prefs.edit().putString("model_backup", value.trim()).apply()

    var language: String
        get() = prefs.getString("language", "") ?: ""
        set(value) = prefs.edit().putString("language", value.trim()).apply()

    /** Words and names the user wants heard right, one per line (like Wispr Flow's personal dictionary). */
    var dictionary: String
        get() = prefs.getString("dictionary", "") ?: ""
        set(value) = prefs.edit().putString("dictionary", value.trim()).apply()

    fun dictionaryWords(): List<String> =
        dictionary.split('\n', ',').map { it.trim() }.filter { it.length in 2..60 }.distinct().take(200)

    /** Who SpaceJump should be: tone, name, how it talks. */
    var persona: String
        get() = prefs.getString("persona", "") ?: ""
        set(value) = prefs.edit().putString("persona", value.trim()).apply()

    /** The user's own standing rules and instructions for the assistant. */
    var rules: String
        get() = prefs.getString("rules", "") ?: ""
        set(value) = prefs.edit().putString("rules", value.trim()).apply()

    /** Send the AI exactly what was heard, slips and all, so it works out what was meant. */
    var rawWords: Boolean
        get() = prefs.getBoolean("raw_words", true)
        set(value) = prefs.edit().putBoolean("raw_words", value).apply()

    /** How long later words still join the earlier request, in seconds. */
    var contextSeconds: Int
        get() = prefs.getInt("context_seconds", 120)
        set(value) = prefs.edit().putInt("context_seconds", value).apply()
}
