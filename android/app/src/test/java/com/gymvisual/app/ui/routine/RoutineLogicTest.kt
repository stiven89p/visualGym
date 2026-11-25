package com.gymvisual.app.ui.routine

import com.gymvisual.app.data.local.db.LastLocalSet
import com.gymvisual.app.data.local.db.PlanExerciseEntity
import com.gymvisual.app.data.local.db.SetEntity
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class RoutineLogicTest {

    private fun row(reps: String = "10", series: Int = 3, kg: Double? = 40.0, ultimaKg: Double? = null, ultimaReps: Int? = null) =
        PlanExerciseEntity(
            id = "fila",
            planId = "plan",
            exerciseId = "ej",
            nombre = "Press de banca",
            grupo = "Pecho",
            equipo = "Barra",
            orden = 1,
            series = series,
            reps = reps,
            pesoObjetivoKg = kg,
            ultimaPesoKg = ultimaKg,
            ultimaReps = ultimaReps,
        )

    private fun done(n: Int, kg: Double?, reps: Int) =
        SetEntity(id = "s$n", sessionId = "ses", exerciseId = "ej", nSerie = n, pesoKg = kg, reps = reps, hechaEn = n.toLong())

    @Test
    fun parsesRepsAndTime() {
        assertEquals(RepsTarget(10, false), parseReps("10"))
        assertEquals(RepsTarget(45, true), parseReps("45 s"))
        assertEquals(RepsTarget(30, true), parseReps("30s"))
        assertEquals(RepsTarget(8, false), parseReps("8-12"))
        assertEquals(RepsTarget(10, false), parseReps("al fallo"))
    }

    @Test
    fun startsWithThePlanTarget() {
        val p = RoutineLogic.build(row(), lastLocal = null, doneInSession = emptyList())
        assertEquals(List(3) { SetSlot(40.0, 10, false) }, p.sets)
        assertEquals(0, p.current)
        assertFalse(p.bodyweight)
        assertNull(p.lastText)
    }

    @Test
    fun lastTimePrefersWhatWasDoneOnThePhone() {
        val server = row(ultimaKg = 35.0, ultimaReps = 10)
        assertEquals("35 kg × 10", RoutineLogic.build(server, null, emptyList()).lastText)
        val local = LastLocalSet("ej", pesoKg = 37.5, reps = 8, hechaEn = 1)
        assertEquals("37,5 kg × 8", RoutineLogic.build(server, local, emptyList()).lastText)
    }

    @Test
    fun resumesASessionWithTheSetsAlreadyDone() {
        val p = RoutineLogic.build(row(), null, listOf(done(1, 42.5, 9), done(2, 42.5, 8)))
        assertEquals(listOf(SetSlot(42.5, 9, true), SetSlot(42.5, 8, true), SetSlot(40.0, 10, false)), p.sets)
        assertEquals(2, p.current)
    }

    @Test
    fun extraSetsDoneInTheSessionAreKept() {
        val p = RoutineLogic.build(row(series = 2), null, (1..3).map { done(it, 40.0, 10) })
        assertEquals(3, p.sets.size)
        assertTrue(p.allDone)
    }

    @Test
    fun changesApplyToCurrentAndRemainingSetsOnly() {
        var p = RoutineLogic.build(row(), null, listOf(done(1, 40.0, 10)))
        p = RoutineLogic.changeKg(p, KG_STEP)
        p = RoutineLogic.changeReps(p, -2)
        assertEquals(listOf(SetSlot(40.0, 10, true), SetSlot(42.5, 8, false), SetSlot(42.5, 8, false)), p.sets)
    }

    @Test
    fun weightAndRepsHaveLimits() {
        var p = RoutineLogic.build(row(kg = 2.5, reps = "1"), null, emptyList())
        p = RoutineLogic.changeKg(p, -KG_STEP)
        p = RoutineLogic.changeKg(p, -KG_STEP)
        p = RoutineLogic.changeReps(p, -1)
        assertEquals(SetSlot(0.0, 1, false), p.sets[0])
    }

    @Test
    fun weightNeverGoesAboveWhatTheServerAccepts() {
        var p = RoutineLogic.build(row(kg = 997.5), null, emptyList())
        p = RoutineLogic.changeKg(p, KG_STEP)
        p = RoutineLogic.changeKg(p, KG_STEP)
        assertEquals(MAX_KG, p.sets[0].kg, 0.0)
    }

    @Test
    fun bodyweightSavesNullUnlessThereIsExtraWeight() {
        val p = RoutineLogic.build(row(kg = null, reps = "45 s"), null, emptyList())
        assertTrue(p.bodyweight)
        assertTrue(p.target.isTime)
        assertNull(RoutineLogic.kgToSave(p, p.sets[0]))
        val loaded = RoutineLogic.changeKg(p, 5.0)
        assertEquals(5.0, RoutineLogic.kgToSave(loaded, loaded.sets[0]))
    }

    @Test
    fun totalsCountDoneSetsAndSkipTimedVolume() {
        var press = RoutineLogic.build(row(), null, emptyList())
        press = RoutineLogic.markDone(press, 0)
        press = RoutineLogic.markDone(press, 1)
        var plancha = RoutineLogic.build(row(kg = null, reps = "45 s"), null, emptyList())
        plancha = RoutineLogic.markDone(plancha, 0)
        assertEquals(3 to 800.0, RoutineLogic.totals(listOf(press, plancha)))
    }

    @Test
    fun formatsNumbersTheSpanishWay() {
        assertEquals("37,5", formatKg(37.5))
        assertEquals("40", formatKg(40.0))
        assertEquals("2,25", formatKg(2.25))
        assertEquals("7.250", formatThousands(7250.0))
        assertEquals(45, RoutineLogic.estimatedMinutes(listOf(4, 4, 3, 3, 3, 3).map { row(series = it) }))
    }

    @Test
    fun spokenDurationReadsMinutesAndSeconds() {
        assertEquals("1 minuto 30 segundos", spokenDuration(90))
        assertEquals("2 minutos", spokenDuration(120))
        assertEquals("45 segundos", spokenDuration(45))
        assertEquals("1 segundo", spokenDuration(1))
        assertEquals("0 segundos", spokenDuration(-3))
    }

    @Test
    fun restAnnouncementChangesEvery15SecondsAndInTheLastFive() {
        assertEquals("Descanso: quedan 1 minuto 30 segundos", restAnnouncement(90))
        assertEquals(restAnnouncement(89), restAnnouncement(76))
        assertEquals("Descanso: quedan 15 segundos", restAnnouncement(6))
        assertEquals("Descanso: quedan 5 segundos", restAnnouncement(5))
        assertEquals("Descanso: quedan 3 segundos", restAnnouncement(3))
    }
}
