package com.gymvisual.app.data.local.db

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Transaction
import kotlinx.coroutines.flow.Flow

@Dao
interface PlanDao {
    @Transaction
    @Query("SELECT * FROM plan WHERE userId = :userId LIMIT 1")
    fun observe(userId: String): Flow<PlanWithExercises?>

    @Transaction
    @Query("SELECT * FROM plan WHERE userId = :userId LIMIT 1")
    suspend fun get(userId: String): PlanWithExercises?

    @Query("DELETE FROM plan")
    suspend fun clear()

    @Insert
    suspend fun insert(plan: PlanEntity)

    @Insert
    suspend fun insertExercises(exercises: List<PlanExerciseEntity>)

    /** Cambia el plan guardado por el que acaba de llegar (o lo borra si ya no tiene). */
    @Transaction
    suspend fun replace(plan: PlanEntity?, exercises: List<PlanExerciseEntity>) {
        clear()
        if (plan != null) {
            insert(plan)
            insertExercises(exercises)
        }
    }
}

@Dao
interface WorkoutDao {
    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun insertSession(session: SessionEntity)

    @Insert
    suspend fun insertSet(set: SetEntity)

    @Query(
        "UPDATE workout_session SET terminadaEn = :terminadaEn, syncState = 0, version = version + 1 " +
            "WHERE id = :id",
    )
    suspend fun finish(id: String, terminadaEn: Long)

    @Query(
        "SELECT * FROM workout_session WHERE userId = :userId AND terminadaEn IS NULL " +
            "ORDER BY iniciadaEn DESC LIMIT 1",
    )
    suspend fun activeSession(userId: String): SessionEntity?

    @Query(
        "SELECT * FROM workout_session WHERE userId = :userId AND terminadaEn IS NULL " +
            "ORDER BY iniciadaEn DESC LIMIT 1",
    )
    fun observeActiveSession(userId: String): Flow<SessionEntity?>

    @Query("SELECT * FROM workout_session WHERE userId = :userId AND terminadaEn IS NULL")
    suspend fun openSessions(userId: String): List<SessionEntity>

    @Query("SELECT * FROM set_log WHERE sessionId = :sessionId ORDER BY hechaEn")
    suspend fun setsOf(sessionId: String): List<SetEntity>

    @Query("SELECT MAX(hechaEn) FROM set_log WHERE sessionId = :sessionId")
    suspend fun lastSetTime(sessionId: String): Long?

    @Query("SELECT syncState FROM workout_session WHERE id = :id")
    fun observeSyncState(id: String): Flow<Int?>

    /** Inicio de cada sesión desde `from` (para la semana). */
    @Query("SELECT iniciadaEn FROM workout_session WHERE userId = :userId AND iniciadaEn >= :from")
    fun observeStartsSince(userId: String, from: Long): Flow<List<Long>>

    @Query(
        "SELECT (SELECT COUNT(*) FROM workout_session WHERE userId = :userId AND syncState = 0) + " +
            "(SELECT COUNT(*) FROM set_log s JOIN workout_session w ON w.id = s.sessionId " +
            "WHERE w.userId = :userId AND s.syncState = 0)",
    )
    fun observePendingCount(userId: String): Flow<Int>

    /** Última serie de cada ejercicio hecha en este teléfono (SQLite devuelve la fila del MAX). */
    @Query(
        "SELECT s.exerciseId AS exerciseId, s.pesoKg AS pesoKg, s.reps AS reps, " +
            "MAX(s.hechaEn) AS hechaEn FROM set_log s JOIN workout_session w ON w.id = s.sessionId " +
            "WHERE w.userId = :userId GROUP BY s.exerciseId",
    )
    fun observeLastSets(userId: String): Flow<List<LastLocalSet>>

    // --- Sincronización ---------------------------------------------------------

    @Query("SELECT * FROM workout_session WHERE userId = :userId AND syncState = 0 LIMIT :limit")
    suspend fun pendingSessions(userId: String, limit: Int): List<SessionEntity>

    @Query(
        "SELECT s.* FROM set_log s JOIN workout_session w ON w.id = s.sessionId " +
            "WHERE w.userId = :userId AND s.syncState = 0 " +
            "AND (w.syncState = 1 OR w.id IN (:sessionsInBatch)) LIMIT :limit",
    )
    suspend fun pendingSets(userId: String, sessionsInBatch: List<String>, limit: Int): List<SetEntity>

    /** Marca la sesión con el estado dado si no cambió desde que se leyó para enviarla. */
    @Query("UPDATE workout_session SET syncState = :state WHERE id = :id AND version = :version")
    suspend fun markSession(id: String, version: Int, state: Int)

    @Query("UPDATE set_log SET syncState = :state WHERE id IN (:ids)")
    suspend fun markSets(ids: List<String>, state: Int)

    /** Si el servidor rechaza una sesión, sus series pendientes tampoco podrán entrar nunca. */
    @Query("UPDATE set_log SET syncState = 2 WHERE sessionId = :sessionId AND syncState = 0")
    suspend fun rejectPendingSetsOf(sessionId: String)

    @Query("SELECT COUNT(*) FROM set_log WHERE sessionId = :sessionId AND syncState = 0")
    fun observePendingSetsOf(sessionId: String): Flow<Int>
}
