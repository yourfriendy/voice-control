package com.spacejump.app.ui

import android.animation.ArgbEvaluator
import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RadialGradient
import android.graphics.Shader
import android.graphics.SweepGradient
import android.util.AttributeSet
import android.view.View
import android.view.animation.LinearInterpolator

/** The living orb: breathes when idle, ripples while listening, swirls while thinking. */
class OrbView @JvmOverloads constructor(context: Context, attrs: AttributeSet? = null) : View(context, attrs) {
    enum class State(val a: String, val b: String, val energy: Float, val speed: Float) {
        IDLE("#B6F24A", "#4DE1D2", 0.25f, 0.6f),
        LISTENING("#4DE1D2", "#8B7CFF", 1f, 1f),
        THINKING("#8B7CFF", "#4DE1D2", 0.7f, 2.4f),
        ACTING("#B6F24A", "#FFD54F", 0.9f, 1.6f),
        DONE("#B6F24A", "#4DE1D2", 0.5f, 0.8f),
        ERROR("#FF8A8A", "#FFD54F", 0.6f, 1f),
    }

    var state: State = State.IDLE
        set(value) {
            field = value
            if (!Motion.on(context)) { // no animation: show the state's look straight away
                colorA = Color.parseColor(value.a); colorB = Color.parseColor(value.b)
                energy = value.energy * 0.6f; speed = 0f
                invalidate()
            }
        }

    private val fill = Paint(Paint.ANTI_ALIAS_FLAG)
    private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val argb = ArgbEvaluator()
    private var colorA = Color.parseColor(State.IDLE.a)
    private var colorB = Color.parseColor(State.IDLE.b)
    private var energy = State.IDLE.energy
    private var speed = State.IDLE.speed
    private var phase = 0f
    private var lvl = 0f

    /** Live voice loudness 0 to 1; the orb swells and the ring dances with it. */
    @Volatile var level = 0f
    private val bars = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeCap = Paint.Cap.ROUND; style = Paint.Style.STROKE }
    private var last = 0L
    private val animator = ValueAnimator.ofFloat(0f, 1f).apply {
        duration = 1000
        repeatCount = ValueAnimator.INFINITE
        interpolator = LinearInterpolator()
        addUpdateListener { step() }
    }

    override fun onAttachedToWindow() { super.onAttachedToWindow(); last = System.nanoTime(); if (Motion.on(context)) animator.start() }
    override fun onDetachedFromWindow() { animator.cancel(); super.onDetachedFromWindow() }

    private fun step() {
        val now = System.nanoTime()
        val dt = ((now - last) / 1e9f).coerceIn(0f, 0.1f)
        last = now
        val k = 1f - Math.pow(0.02, dt.toDouble()).toFloat() // ease toward the state's look
        colorA = argb.evaluate(k, colorA, Color.parseColor(state.a)) as Int
        colorB = argb.evaluate(k, colorB, Color.parseColor(state.b)) as Int
        energy += (state.energy - energy) * k
        speed += (state.speed - speed) * k
        phase += dt * speed
        lvl += (level - lvl) * (1f - Math.pow(0.0005, dt.toDouble()).toFloat())
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        val cx = width / 2f; val cy = height / 2f
        val base = minOf(width, height) / 2f
        val r = base * 0.5f * (1f + 0.035f * Math.sin(phase * 2.1).toFloat() + 0.16f * lvl)

        // soft outer glow
        fill.shader = RadialGradient(cx, cy, base, intArrayOf(withAlpha(colorA, (70 * energy).toInt()), withAlpha(colorB, (26 * energy).toInt()), 0), floatArrayOf(0.3f, 0.65f, 1f), Shader.TileMode.CLAMP)
        canvas.drawCircle(cx, cy, base, fill)

        // ripples
        for (i in 0 until 3) {
            val p = ((phase * 0.45f + i / 3f) % 1f)
            ring.strokeWidth = 2f + 3f * (1f - p)
            ring.color = withAlpha(if (i % 2 == 0) colorA else colorB, ((1f - p) * 120 * energy).toInt())
            canvas.drawCircle(cx, cy, r * (1.05f + 0.85f * p), ring)
        }

        // waveform ring: 56 bars that dance with the voice
        if (energy > 0.4f) {
            val n = 56
            bars.strokeWidth = base * 0.022f
            for (i in 0 until n) {
                val a = (i.toFloat() / n) * Math.PI.toFloat() * 2f + phase * 0.25f
                val wob = 0.5f + 0.5f * Math.sin((i * 0.9f + phase * 5f).toDouble()).toFloat() * Math.sin((i * 0.37f - phase * 2f).toDouble()).toFloat()
                val len = r * (0.06f + 0.5f * lvl * (0.35f + wob))
                val r0 = r * 1.22f
                bars.color = withAlpha(if (i % 2 == 0) colorA else colorB, (60 + 170 * lvl).toInt())
                canvas.drawLine(cx + r0 * Math.cos(a.toDouble()).toFloat(), cy + r0 * Math.sin(a.toDouble()).toFloat(), cx + (r0 + len) * Math.cos(a.toDouble()).toFloat(), cy + (r0 + len) * Math.sin(a.toDouble()).toFloat(), bars)
            }
        }

        // body
        val ox = cx + r * 0.25f * Math.cos(phase * 0.9).toFloat()
        val oy = cy + r * 0.25f * Math.sin(phase * 0.7).toFloat()
        fill.shader = RadialGradient(ox - r * 0.2f, oy - r * 0.25f, r * 1.5f, intArrayOf(Color.WHITE, colorA, colorB, darken(colorB)), floatArrayOf(0f, 0.28f, 0.7f, 1f), Shader.TileMode.CLAMP)
        canvas.drawCircle(cx, cy, r, fill)

        // swirling light inside
        canvas.save()
        canvas.rotate(phase * 40f, cx, cy)
        fill.shader = SweepGradient(cx, cy, intArrayOf(0, withAlpha(Color.WHITE, 90), 0, withAlpha(colorB, 110), 0), floatArrayOf(0f, 0.2f, 0.5f, 0.75f, 1f))
        canvas.drawCircle(cx, cy, r, fill)
        canvas.restore()
        fill.shader = null
    }

    private fun withAlpha(c: Int, a: Int) = (c and 0x00FFFFFF) or (a.coerceIn(0, 255) shl 24)
    private fun darken(c: Int) = Color.rgb((Color.red(c) * 0.35f).toInt(), (Color.green(c) * 0.35f).toInt(), (Color.blue(c) * 0.5f).toInt())
}
