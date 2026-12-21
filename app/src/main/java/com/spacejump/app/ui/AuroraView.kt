package com.spacejump.app.ui

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RadialGradient
import android.graphics.Shader
import android.util.AttributeSet
import android.view.View
import android.view.animation.LinearInterpolator

/** A slow, calm drift of soft colored light behind the screen. */
class AuroraView @JvmOverloads constructor(context: Context, attrs: AttributeSet? = null) : View(context, attrs) {
    private class Blob(val color: Int, val radius: Float, val sx: Float, val sy: Float, val px: Float, val py: Float)

    private val blobs = listOf(
        Blob(Color.parseColor("#8B7CFF"), 0.75f, 1f, 2f, 0f, 1f),
        Blob(Color.parseColor("#4DE1D2"), 0.65f, 2f, 1f, 2f, 0f),
        Blob(Color.parseColor("#B6F24A"), 0.45f, 3f, 1f, 4f, 3f),
    )
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private class Star(val x: Float, val y: Float, val size: Float, val speed: Float, val phase: Float, val depth: Float)
    private val stars = java.util.Random(7).let { r -> List(90) { Star(r.nextFloat(), r.nextFloat(), 0.6f + r.nextFloat() * 1.6f, 0.6f + r.nextFloat() * 2f, r.nextFloat() * 6.28f, 0.2f + r.nextFloat() * 0.8f) } }
    private val streak = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeCap = Paint.Cap.ROUND; style = Paint.Style.STROKE }
    private val shaders = HashMap<Int, RadialGradient>()
    private var t = 0f
    private val animator = ValueAnimator.ofFloat(0f, (Math.PI * 2).toFloat()).apply {
        duration = 40_000
        repeatCount = ValueAnimator.INFINITE
        interpolator = LinearInterpolator()
        addUpdateListener { t = it.animatedValue as Float; invalidate() }
    }

    override fun onAttachedToWindow() { super.onAttachedToWindow(); if (Motion.on(context)) animator.start() }
    override fun onDetachedFromWindow() { animator.cancel(); super.onDetachedFromWindow() }

    override fun onDraw(canvas: Canvas) {
        canvas.drawColor(Color.parseColor("#070816"))
        val w = width.toFloat(); val h = height.toFloat()
        blobs.forEachIndexed { i, b ->
            val r = maxOf(w, h) * b.radius
            val shader = shaders.getOrPut(i) {
                RadialGradient(0f, 0f, r, intArrayOf((b.color and 0x00FFFFFF) or 0x40000000, (b.color and 0x00FFFFFF)), null, Shader.TileMode.CLAMP)
            }
            paint.shader = shader
            val x = w * (0.5f + 0.42f * Math.sin((t * b.sx + b.px).toDouble()).toFloat())
            val y = h * (0.5f + 0.42f * Math.cos((t * b.sy + b.py).toDouble()).toFloat())
            canvas.save(); canvas.translate(x, y); canvas.drawCircle(0f, 0f, r, paint); canvas.restore()
        }
        paint.shader = null
        val d = resources.displayMetrics.density
        for (s in stars) {
            val tw = 0.5f + 0.5f * Math.sin((t * s.speed * 6 + s.phase).toDouble()).toFloat()
            paint.color = Color.argb((40 + 170 * tw * s.depth).toInt(), 255, 255, 255)
            val sx = (s.x * w + Math.sin((t + s.phase).toDouble()).toFloat() * 6f * s.depth * d) % w
            canvas.drawCircle(sx, s.y * h, s.size * d * (0.6f + 0.5f * s.depth), paint)
        }
        // a shooting star crosses the sky about every 8 seconds
        val cycle = (t / (Math.PI * 2).toFloat() * 5f) % 1f
        if (cycle < 0.14f) {
            val k = cycle / 0.14f
            val hx = w * (0.15f + 0.8f * k); val hy = h * (0.05f + 0.3f * k)
            val tail = w * 0.16f
            streak.strokeWidth = 2f * d
            streak.shader = android.graphics.LinearGradient(hx, hy, hx - tail, hy - tail * 0.4f, Color.argb((230 * (1f - k * 0.6f)).toInt(), 255, 255, 255), 0, Shader.TileMode.CLAMP)
            canvas.drawLine(hx, hy, hx - tail, hy - tail * 0.4f, streak)
            streak.shader = null
        }
    }

    override fun onSizeChanged(w: Int, h: Int, ow: Int, oh: Int) { shaders.clear(); super.onSizeChanged(w, h, ow, oh) }
}
