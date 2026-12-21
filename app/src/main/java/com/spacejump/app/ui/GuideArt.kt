package com.spacejump.app.ui

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.util.AttributeSet
import android.view.View
import android.view.animation.LinearInterpolator

/** A looping animated demo of each setup step: a little phone showing exactly what to tap. */
class GuideArt @JvmOverloads constructor(context: Context, attrs: AttributeSet? = null) : View(context, attrs) {
    var step = 0
        set(v) { field = v; invalidate() }

    private val p = Paint(Paint.ANTI_ALIAS_FLAG)
    private var t = 0f
    private val rect = RectF()
    private val animator = ValueAnimator.ofFloat(0f, 1f).apply {
        duration = 5200
        repeatCount = ValueAnimator.INFINITE
        interpolator = LinearInterpolator()
        addUpdateListener { t = it.animatedValue as Float; invalidate() }
    }

    private val lime = Color.parseColor("#B6F24A")
    private val aqua = Color.parseColor("#4DE1D2")
    private val violet = Color.parseColor("#8B7CFF")

    override fun onAttachedToWindow() { super.onAttachedToWindow(); if (Motion.on(context)) animator.start() else { t = 0.8f; invalidate() } }
    override fun onDetachedFromWindow() { animator.cancel(); super.onDetachedFromWindow() }

    private fun dp(v: Float) = v * resources.displayMetrics.density
    private fun seg(a: Float, b: Float) = ((t - a) / (b - a)).coerceIn(0f, 1f)
    private fun ease(x: Float) = x * x * (3 - 2 * x)
    private fun lerp(a: Float, b: Float, x: Float) = a + (b - a) * x

    private fun fillRR(l: Float, tp: Float, r: Float, b: Float, rad: Float, color: Int) {
        p.style = Paint.Style.FILL; p.color = color
        rect.set(l, tp, r, b); p.shader = null
        (rect).let { /* reuse */ }
        canvasRef?.drawRoundRect(rect, rad, rad, p)
    }

    private var canvasRef: Canvas? = null

    override fun onDraw(canvas: Canvas) {
        canvasRef = canvas
        val h = height.toFloat(); val w = width.toFloat()
        val ph = h * 0.94f; val pw = minOf(ph * 0.54f, w * 0.7f)
        val x0 = (w - pw) / 2f; val y0 = (h - ph) / 2f
        // phone glow + body
        p.style = Paint.Style.FILL; p.color = Color.parseColor("#1A8B7CFF")
        rect.set(x0 - dp(10f), y0 - dp(10f), x0 + pw + dp(10f), y0 + ph + dp(10f)); canvas.drawRoundRect(rect, dp(44f), dp(44f), p)
        fillRR(x0, y0, x0 + pw, y0 + ph, dp(34f), Color.parseColor("#0E1030"))
        p.style = Paint.Style.STROKE; p.strokeWidth = dp(2f); p.color = Color.parseColor("#44FFFFFF")
        rect.set(x0, y0, x0 + pw, y0 + ph); canvas.drawRoundRect(rect, dp(34f), dp(34f), p)
        val sx = x0 + dp(14f); val sw = pw - dp(28f); val sy = y0 + dp(34f); val sh = ph - dp(60f)
        when (step) {
            0 -> accessibility(canvas, sx, sy, sw, sh)
            1 -> dialog(canvas, sx, sy, sw, sh, "Allow SpaceJump to record audio?", "Allow", false)
            2 -> dialog(canvas, sx, sy, sw, sh, "Let SpaceJump run in the background?", "Allow", true)
            else -> keyField(canvas, sx, sy, sw, sh)
        }
    }

    private fun bar(c: Canvas, x: Float, y: Float, w: Float, color: Int = Color.parseColor("#22FFFFFF"), hgt: Float = 8f) {
        p.style = Paint.Style.FILL; p.shader = null; p.color = color
        rect.set(x, y, x + w, y + dp(hgt)); c.drawRoundRect(rect, dp(4f), dp(4f), p)
    }

    private fun finger(c: Canvas, x: Float, y: Float, press: Float) {
        p.style = Paint.Style.FILL; p.color = Color.parseColor("#55FFFFFF"); c.drawCircle(x, y, dp(17f) * (1f - 0.15f * press), p)
        p.color = Color.parseColor("#CCFFFFFF"); c.drawCircle(x, y, dp(7f), p)
        if (press > 0f && press < 1f) {
            p.style = Paint.Style.STROKE; p.strokeWidth = dp(2f); p.color = Color.argb(((1f - press) * 160).toInt(), 255, 255, 255)
            c.drawCircle(x, y, dp(17f) + dp(26f) * press, p)
        }
    }

    private fun check(c: Canvas, cx: Float, cy: Float, s: Float) {
        if (s <= 0f) return
        p.style = Paint.Style.FILL; p.color = lime; c.drawCircle(cx, cy, dp(16f) * s, p)
        p.style = Paint.Style.STROKE; p.strokeWidth = dp(3f); p.color = Color.parseColor("#0B0C1A"); p.strokeCap = Paint.Cap.ROUND
        val path = Path(); path.moveTo(cx - dp(7f) * s, cy); path.lineTo(cx - dp(2f) * s, cy + dp(5f) * s); path.lineTo(cx + dp(8f) * s, cy - dp(5f) * s)
        c.drawPath(path, p)
    }

    private fun accessibility(c: Canvas, x: Float, y: Float, w: Float, h: Float) {
        bar(c, x, y, w * 0.5f, Color.parseColor("#55FFFFFF"), 12f)
        val rowH = dp(54f); val top = y + dp(30f)
        for (i in 0..3) {
            val ry = top + i * rowH
            val mine = i == 1
            p.style = Paint.Style.FILL; p.color = if (mine) Color.parseColor("#2AB6F24A") else Color.parseColor("#0FFFFFFF")
            rect.set(x, ry, x + w, ry + rowH - dp(8f)); c.drawRoundRect(rect, dp(14f), dp(14f), p)
            bar(c, x + dp(14f), ry + dp(14f), w * (if (mine) 0.42f else 0.3f + 0.08f * i), if (mine) lime else Color.parseColor("#33FFFFFF"), 9f)
            bar(c, x + dp(14f), ry + dp(30f), w * 0.26f, Color.parseColor("#1AFFFFFF"), 6f)
            if (mine) {
                val on = ease(seg(0.5f, 0.62f))
                val tx = x + w - dp(54f); val ty = ry + dp(10f)
                p.color = blend(Color.parseColor("#44FFFFFF"), lime, on)
                rect.set(tx, ty, tx + dp(40f), ty + dp(22f)); c.drawRoundRect(rect, dp(11f), dp(11f), p)
                p.color = Color.WHITE; c.drawCircle(tx + dp(11f) + dp(18f) * on, ty + dp(11f), dp(8f), p)
            }
        }
        val tgtX = x + w - dp(34f); val tgtY = top + 1 * rowH + dp(21f)
        val move = ease(seg(0.05f, 0.45f))
        val fx = lerp(x + w * 0.9f, tgtX, move); val fy = lerp(y + h * 0.95f, tgtY, move)
        finger(c, fx, fy, seg(0.46f, 0.62f).takeIf { it > 0f } ?: 0f)
        check(c, x + w - dp(20f), y + dp(4f), ease(seg(0.7f, 0.82f)) * (1f - seg(0.95f, 1f)))
    }

    private fun dialog(c: Canvas, x: Float, y: Float, w: Float, h: Float, title: String, button: String, battery: Boolean) {
        val show = 1f - ease(seg(0.62f, 0.72f))
        val a = (show * 255).toInt()
        val dx = x + dp(4f); val dw = w - dp(8f); val dy = y + h * 0.22f; val dh = h * 0.42f
        p.style = Paint.Style.FILL; p.color = Color.argb((a * 0.16f).toInt(), 255, 255, 255)
        rect.set(dx, dy, dx + dw, dy + dh); c.drawRoundRect(rect, dp(20f), dp(20f), p)
        bar(c, dx + dp(16f), dy + dp(18f), dw * 0.7f, Color.argb((a * 0.5f).toInt(), 255, 255, 255), 10f)
        bar(c, dx + dp(16f), dy + dp(38f), dw * 0.5f, Color.argb((a * 0.2f).toInt(), 255, 255, 255), 7f)
        val bx = dx + dw - dp(86f); val by = dy + dh - dp(46f)
        p.color = Color.argb(a, 182, 242, 74); rect.set(bx, by, bx + dp(72f), by + dp(32f)); c.drawRoundRect(rect, dp(16f), dp(16f), p)
        bar(c, bx + dp(18f), by + dp(12f), dp(36f), Color.argb(a, 11, 12, 26), 8f)
        val move = ease(seg(0.1f, 0.5f))
        val fx = lerp(x + w * 0.85f, bx + dp(36f), move); val fy = lerp(y + h * 0.9f, by + dp(16f), move)
        if (show > 0.01f) finger(c, fx, fy, seg(0.5f, 0.64f))
        val done = ease(seg(0.7f, 0.82f)) * (1f - seg(0.95f, 1f))
        val cx = x + w / 2f; val cy = y + h * 0.42f
        p.style = Paint.Style.STROKE; p.strokeWidth = dp(4f); p.strokeCap = Paint.Cap.ROUND; p.color = Color.argb((done * 255).toInt(), 77, 225, 210)
        if (battery) {
            rect.set(cx - dp(34f), cy - dp(18f), cx + dp(30f), cy + dp(18f)); c.drawRoundRect(rect, dp(8f), dp(8f), p)
            p.style = Paint.Style.FILL; p.color = Color.argb((done * 255).toInt(), 182, 242, 74)
            rect.set(cx - dp(28f), cy - dp(12f), cx - dp(28f) + dp(52f) * done, cy + dp(12f)); c.drawRoundRect(rect, dp(5f), dp(5f), p)
            rect.set(cx + dp(33f), cy - dp(6f), cx + dp(39f), cy + dp(6f)); c.drawRoundRect(rect, dp(2f), dp(2f), p)
        } else {
            rect.set(cx - dp(12f), cy - dp(34f), cx + dp(12f), cy + dp(6f)); c.drawRoundRect(rect, dp(12f), dp(12f), p)
            val arc = RectF(cx - dp(22f), cy - dp(18f), cx + dp(22f), cy + dp(22f)); c.drawArc(arc, 0f, 180f, false, p)
            c.drawLine(cx, cy + dp(22f), cx, cy + dp(34f), p)
        }
        check(c, cx, y + h * 0.72f, done)
    }

    private fun keyField(c: Canvas, x: Float, y: Float, w: Float, h: Float) {
        bar(c, x + dp(6f), y + h * 0.18f, w * 0.4f, Color.parseColor("#55FFFFFF"), 11f)
        val fy = y + h * 0.3f
        p.style = Paint.Style.FILL; p.color = Color.parseColor("#14FFFFFF"); rect.set(x, fy, x + w, fy + dp(46f)); c.drawRoundRect(rect, dp(14f), dp(14f), p)
        p.style = Paint.Style.STROKE; p.strokeWidth = dp(1.5f); p.color = blend(Color.parseColor("#33FFFFFF"), aqua, seg(0.05f, 0.2f)); c.drawRoundRect(rect, dp(14f), dp(14f), p)
        val n = (seg(0.12f, 0.6f) * 12).toInt()
        p.style = Paint.Style.FILL; p.color = Color.WHITE
        for (i in 0 until n) c.drawCircle(x + dp(18f) + i * dp(11f), fy + dp(23f), dp(3.5f), p)
        if ((t * 10).toInt() % 2 == 0 && t < 0.62f) { p.color = aqua; c.drawRect(x + dp(18f) + n * dp(11f), fy + dp(13f), x + dp(20f) + n * dp(11f), fy + dp(33f), p) }
        val by = fy + dp(70f); val bw = dp(96f)
        p.color = violet; rect.set(x + w - bw, by, x + w, by + dp(36f)); c.drawRoundRect(rect, dp(18f), dp(18f), p)
        bar(c, x + w - bw + dp(26f), by + dp(14f), dp(44f), Color.WHITE, 8f)
        val move = ease(seg(0.55f, 0.7f))
        val fx = lerp(x + w * 0.5f, x + w - bw / 2f, move); val fy2 = lerp(by + dp(110f), by + dp(18f), move)
        if (t > 0.5f) finger(c, fx, fy2, seg(0.72f, 0.84f))
        check(c, x + w / 2f, by + dp(86f), ease(seg(0.84f, 0.93f)) * (1f - seg(0.97f, 1f)))
    }

    private fun blend(a: Int, b: Int, x: Float): Int = Color.argb(
        (Color.alpha(a) + (Color.alpha(b) - Color.alpha(a)) * x).toInt(), (Color.red(a) + (Color.red(b) - Color.red(a)) * x).toInt(),
        (Color.green(a) + (Color.green(b) - Color.green(a)) * x).toInt(), (Color.blue(a) + (Color.blue(b) - Color.blue(a)) * x).toInt(),
    )
}
