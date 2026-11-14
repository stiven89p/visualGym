package com.gymvisual.app.ui.progress

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ChartTest {

    @Test
    fun scalesPointsBetweenLowAndHigh() {
        val c = chartOf(listOf(30.0, null, 35.0, 40.0))!!
        assertEquals(30.0, c.low, 0.0)
        assertEquals(40.0, c.high, 0.0)
        // x de 0 a 1 según la semana; y de 0 (mínimo) a 1 (máximo). Las semanas sin dato se saltan.
        assertEquals(listOf(0f to 0f, 2 / 3f to 0.5f, 1f to 1f), c.points)
    }

    @Test
    fun aFlatLineDoesNotDivideByZero() {
        val c = chartOf(listOf(null, 20.0, 20.0))!!
        assertEquals(listOf(0.5f to 0f, 1f to 0f), c.points)
        assertEquals(21.0, c.high, 0.0)
    }

    @Test
    fun noDataNoChart() {
        assertNull(chartOf(listOf(null, null)))
    }
}
