package com.gymvisual.app.data.local.db

import androidx.room.Embedded
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.PrimaryKey
import androidx.room.Relation

/** Estado de envío al servidor de una sesión o una serie. */
object SyncState {
    const val PENDING = 0
    const val SYNCED = 1
    /** El servidor no la aceptó y reenviarla no cambiará nada (p. ej. el ejercicio ya no existe). */
    const val REJECTED = 2
}

/** Plan vigente del socio, descargado para entrenar sin conexión. Solo hay uno a la vez. */
@Entity(tableName = "plan")
data class PlanEntity(
    @PrimaryKey val id: String,
    val userId: String,
    val nombre: String,
    val sesionesPorSemana: Int,
    val descargadoEn: Long,
)

@Entity(
    tableName = "plan_exercise",
    foreignKeys = [
        ForeignKey(
            entity = PlanEntity::class,
            parentColumns = ["id"],
            childColumns = ["planId"],
            onDelete = ForeignKey.CASCADE,
        ),
    ],
    indices = [Index("planId")],
)
data class PlanExerciseEntity(
    @PrimaryKey val id: String,
    val planId: String,
    val exerciseId: String,
    val nombre: String,
    val grupo: String,
    val equipo: String,
    val orden: Int,
    val series: Int,
    /** "10" repeticiones o "45 s". */
    val reps: String,
    /** Nulo = peso corporal. */
    val pesoObjetivoKg: Double?,
    /** Última serie que el servidor conoce de este ejercicio. */
    val ultimaPesoKg: Double?,
    val ultimaReps: Int?,
)

data class PlanWithExercises(
    @Embedded val plan: PlanEntity,
    @Relation(parentColumn = "id", entityColumn = "planId")
    val exercises: List<PlanExerciseEntity>,
) {
    val ordered: List<PlanExerciseEntity> get() = exercises.sortedBy { it.orden }
}

/** Sesión de entrenamiento. El id (UUID) se crea en el teléfono. */
@Entity(tableName = "workout_session", indices = [Index("userId")])
data class SessionEntity(
    @PrimaryKey val id: String,
    val userId: String,
    val planId: String?,
    val planNombre: String?,
    val iniciadaEn: Long,
    val terminadaEn: Long?,
    val syncState: Int = SyncState.PENDING,
    /** Sube con cada cambio: evita marcar como enviada una versión que cambió mientras se enviaba. */
    val version: Int = 0,
)

/** Serie registrada. El id (UUID) se crea en el teléfono. */
@Entity(
    tableName = "set_log",
    foreignKeys = [
        ForeignKey(
            entity = SessionEntity::class,
            parentColumns = ["id"],
            childColumns = ["sessionId"],
            onDelete = ForeignKey.CASCADE,
        ),
    ],
    indices = [Index("sessionId"), Index("exerciseId")],
)
data class SetEntity(
    @PrimaryKey val id: String,
    val sessionId: String,
    val exerciseId: String,
    val nSerie: Int,
    /** Nulo = peso corporal sin lastre. */
    val pesoKg: Double?,
    /** Repeticiones, o segundos en los ejercicios de tiempo. */
    val reps: Int,
    val hechaEn: Long,
    val syncState: Int = SyncState.PENDING,
)

/** Última serie hecha en este teléfono de un ejercicio. */
data class LastLocalSet(
    val exerciseId: String,
    val pesoKg: Double?,
    val reps: Int,
    val hechaEn: Long,
)
