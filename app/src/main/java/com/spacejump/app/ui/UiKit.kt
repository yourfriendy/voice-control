package com.spacejump.app.ui

import android.content.Context
import android.graphics.Typeface
import android.provider.Settings
import androidx.core.content.res.ResourcesCompat
import com.spacejump.app.R

/** The app's type: one family, Inter, in the weights the design uses. */
object UiFont {
    fun medium(c: Context): Typeface = ResourcesCompat.getFont(c, R.font.inter_medium) ?: Typeface.DEFAULT
    fun regular(c: Context): Typeface = ResourcesCompat.getFont(c, R.font.inter) ?: Typeface.DEFAULT
    fun semibold(c: Context): Typeface = ResourcesCompat.getFont(c, R.font.inter_medium)
        ?.let { Typeface.create(it, 700, false) } ?: Typeface.DEFAULT_BOLD
}

/** Honors the phone's "remove animations" setting. */
object Motion {
    fun on(c: Context): Boolean =
        Settings.Global.getFloat(c.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) > 0f
}
