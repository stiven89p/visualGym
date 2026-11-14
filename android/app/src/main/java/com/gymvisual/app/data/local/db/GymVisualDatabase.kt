package com.gymvisual.app.data.local.db

import androidx.room.Database
import androidx.room.RoomDatabase

/**
 * Base local del teléfono: el plan descargado y lo entrenado (pendiente de enviar o ya enviado).
 *
 * Al cambiar una entidad hay que subir `version` y escribir una migración: aquí viven series
 * que quizá aún no se han enviado, así que nunca se usa una migración destructiva.
 */
@Database(
    entities = [PlanEntity::class, PlanExerciseEntity::class, SessionEntity::class, SetEntity::class],
    version = 1,
    exportSchema = true,
)
abstract class GymVisualDatabase : RoomDatabase() {
    abstract fun planDao(): PlanDao
    abstract fun workoutDao(): WorkoutDao
}
