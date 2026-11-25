package com.gymvisual.app.ui.routine

import com.gymvisual.app.data.local.db.LastLocalSet
import com.gymvisual.app.data.local.db.PlanExerciseEntity
import com.gymvisual.app.data.local.db.SetEntity
import kotlin.math.ceil
import kotlin.math.roundToInt

/** Paso de los botones − / + del peso, como en el diseño. */
const val KG_STEP = 2.5
/** Máximo que acepta el servidor. */
const val MAX_KG = 999.0
const val REPS_STEP = 1
const val SECONDS_STEP = 5
const val REST_SECONDS = 90
const val REST_EXTRA_SECONDS = 15

/** Objetivo de repeticiones de una fila del plan: "10" → 10 reps; "45 s" → 45 segundos. */
data class RepsTarget(val value: Int, val isTime: Boolean)

fun parseReps(text: String): RepsTarget {
    val number = Regex("\\d+").find(text)?.value?.toIntOrNull() ?: DEFAULT_REPS
    val isTime = Regex("\\d+\\s*(s|seg|segundos?)\\b", RegexOption.IGNORE_CASE).containsMatchIn(text)
    return RepsTarget(number.coerceAtLeast(1), isTime)
}

private const val DEFAULT_REPS = 10

/** Una serie en pantalla: lo que se va a registrar (o lo que se registró). */
data class SetSlot(val kg: Double, val reps: Int, val done: Boolean)

/** Un ejercicio de la rutina con el estado de sus series. */
data class ExerciseProgress(
    val exercise: PlanExerciseEntity,
    val target: RepsTarget,
    /** Peso corporal: el número de kg es lastre (0 = sin lastre). */
    val bodyweight: Boolean,
    /** "37,5 kg × 10", o null si nunca lo hizo. */
    val lastText: String?,
    val sets: List<SetSlot>,
) {
    /** Índice de la serie que toca ahora; -1 si ya están todas hechas. */
    val current: Int get() = sets.indexOfFirst { !it.done }
    val allDone: Boolean get() = current == -1
    val doneCount: Int get() = sets.count { it.done }
}

object RoutineLogic {

    /**
     * Prepara las series de un ejercicio. Empieza con el objetivo del plan; si es de peso
     * corporal, con el lastre de la última vez. Las ya hechas en esta sesión vuelven marcadas.
     */
    fun build(
        exercise: PlanExerciseEntity,
        lastLocal: LastLocalSet?,
        doneInSession: List<SetEntity>,
    ): ExerciseProgress {
        val target = parseReps(exercise.reps)
        val bodyweight = exercise.pesoObjetivoKg == null
        val lastKg = lastLocal?.pesoKg ?: exercise.ultimaPesoKg
        val lastReps = lastLocal?.reps ?: exercise.ultimaReps
        val startKg = exercise.pesoObjetivoKg ?: if (bodyweight) 0.0 else lastKg ?: 0.0

        val count = maxOf(exercise.series, doneInSession.maxOfOrNull { it.nSerie } ?: 0)
        val byNumber = doneInSession.associateBy { it.nSerie }
        val sets = (1..count).map { n ->
            byNumber[n]?.let { SetSlot(it.pesoKg ?: 0.0, it.reps, done = true) }
                ?: SetSlot(startKg, target.value, done = false)
        }
        val lastText = lastReps?.let { reps ->
            val unit = if (target.isTime) "s" else ""
            when {
                lastKg != null && lastKg > 0 -> "${formatKg(lastKg)} kg × $reps$unit"
                target.isTime -> "$reps s"
                else -> "$reps reps"
            }
        }
        return ExerciseProgress(exercise, target, bodyweight, lastText, sets)
    }

    /** Cambia el peso de la serie actual y de las que faltan (no toca las hechas). */
    fun changeKg(progress: ExerciseProgress, delta: Double): ExerciseProgress {
        val i = progress.current
        if (i < 0) return progress
        val value = roundToQuarter((progress.sets[i].kg + delta).coerceIn(0.0, MAX_KG))
        return progress.copy(sets = progress.sets.map { if (it.done) it else it.copy(kg = value) })
    }

    /** Cambia las repeticiones (o segundos) de la serie actual y de las que faltan. */
    fun changeReps(progress: ExerciseProgress, delta: Int): ExerciseProgress {
        val i = progress.current
        if (i < 0) return progress
        val value = (progress.sets[i].reps + delta).coerceIn(1, MAX_REPS)
        return progress.copy(sets = progress.sets.map { if (it.done) it else it.copy(reps = value) })
    }

    fun markDone(progress: ExerciseProgress, index: Int): ExerciseProgress =
        progress.copy(sets = progress.sets.mapIndexed { j, s -> if (j == index) s.copy(done = true) else s })

    /** Peso a enviar: null si es peso corporal sin lastre. */
    fun kgToSave(progress: ExerciseProgress, slot: SetSlot): Double? =
        if (progress.bodyweight && slot.kg == 0.0) null else slot.kg

    /** Series hechas y volumen (kg × reps; los ejercicios de tiempo no suman volumen). */
    fun totals(exercises: List<ExerciseProgress>): Pair<Int, Double> {
        var sets = 0
        var volume = 0.0
        for (e in exercises) {
            for (s in e.sets) {
                if (!s.done) continue
                sets++
                if (!e.target.isTime) volume += s.kg * s.reps
            }
        }
        return sets to volume
    }

    /** Duración aproximada: unos 2¼ minutos por serie (con descanso), redondeado a 5. */
    fun estimatedMinutes(exercises: List<PlanExerciseEntity>): Int {
        val minutes = exercises.sumOf { it.series } * 2.25
        return (ceil(minutes / 5) * 5).toInt().coerceAtLeast(5)
    }

    private fun roundToQuarter(value: Double): Double = (value * 4).roundToInt() / 4.0

    private const val MAX_REPS = 3600
}

/** "37,5", "40" o "2,25": coma decimal y sin ceros sobrantes. */
fun formatKg(kg: Double): String {
    val text = if (kg % 1.0 == 0.0) kg.toInt().toString() else "%.2f".format(java.util.Locale.ROOT, kg).trimEnd('0')
    return text.replace('.', ',')
}

/** "7.250" con punto de miles, como en el diseño. */
fun formatThousands(value: Double): String =
    "%,d".format(java.util.Locale.GERMANY, value.roundToInt())

/** Duración para lectores de pantalla: "1 minuto 30 segundos", "45 segundos", "2 minutos". */
fun spokenDuration(seconds: Int): String {
    val s = seconds.coerceAtLeast(0)
    val mm = s / 60
    val ss = s % 60
    val parts = buildList {
        if (mm > 0) add(if (mm == 1) "1 minuto" else "$mm minutos")
        if (ss > 0 || mm == 0) add(if (ss == 1) "1 segundo" else "$ss segundos")
    }
    return parts.joinToString(" ")
}

/**
 * Lo que anuncia el lector de pantalla durante el descanso. Cambia solo cada 15 s
 * (y en los 5 últimos), para avisar sin leer el cronómetro cada segundo.
 */
fun restAnnouncement(restLeft: Int): String {
    val shown = if (restLeft <= 5) restLeft else ((restLeft + 14) / 15) * 15
    return "Descanso: quedan ${spokenDuration(shown)}"
}
