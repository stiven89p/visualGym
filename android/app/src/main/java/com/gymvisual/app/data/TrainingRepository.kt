package com.gymvisual.app.data

import android.util.Log
import com.gymvisual.app.data.local.SessionStore
import com.gymvisual.app.data.local.db.LastLocalSet
import com.gymvisual.app.data.local.db.PlanDao
import com.gymvisual.app.data.local.db.PlanEntity
import com.gymvisual.app.data.local.db.PlanExerciseEntity
import com.gymvisual.app.data.local.db.PlanWithExercises
import com.gymvisual.app.data.local.db.SessionEntity
import com.gymvisual.app.data.local.db.SetEntity
import com.gymvisual.app.data.local.db.SyncState
import com.gymvisual.app.data.local.db.WorkoutDao
import com.gymvisual.app.data.remote.GymApi
import com.gymvisual.app.data.remote.SessionDto
import com.gymvisual.app.data.remote.SetDto
import com.gymvisual.app.data.remote.SyncRequest
import com.gymvisual.app.data.sync.SyncScheduler
import java.io.IOException
import java.math.BigDecimal
import java.math.RoundingMode
import java.time.Instant
import java.util.UUID
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import retrofit2.HttpException

enum class RefreshResult { OK, OFFLINE, FAILED }

enum class SyncResult { DONE, RETRY, LOGGED_OUT }

/**
 * Entrenar sin conexión. Todo se escribe primero en el teléfono (Room) y después se envía
 * al servidor con [syncPending], que WorkManager ejecuta cuando hay red.
 */
@OptIn(ExperimentalCoroutinesApi::class)
@Singleton
class TrainingRepository @Inject constructor(
    private val api: GymApi,
    private val store: SessionStore,
    private val planDao: PlanDao,
    private val workoutDao: WorkoutDao,
    private val scheduler: SyncScheduler,
) {
    private val syncMutex = Mutex()

    private val userId: Flow<String?> = store.profile.map { it?.id }.distinctUntilChanged()

    private fun <T> perUser(empty: T, block: (String) -> Flow<T>): Flow<T> =
        userId.flatMapLatest { id -> if (id == null) flowOf(empty) else block(id) }

    private suspend fun currentUserId(): String? = store.profile.first()?.id

    // --- Lectura --------------------------------------------------------------------

    val plan: Flow<PlanWithExercises?> = perUser(null) { planDao.observe(it) }
    val activeSession: Flow<SessionEntity?> = perUser(null) { workoutDao.observeActiveSession(it) }
    val pendingCount: Flow<Int> = perUser(0) { workoutDao.observePendingCount(it) }
    val lastLocalSets: Flow<List<LastLocalSet>> = perUser(emptyList()) { workoutDao.observeLastSets(it) }

    fun sessionStartsSince(from: Long): Flow<List<Long>> =
        perUser(emptyList()) { workoutDao.observeStartsSince(it, from) }

    fun sessionSyncState(sessionId: String): Flow<Int?> = workoutDao.observeSyncState(sessionId)

    suspend fun currentPlan(): PlanWithExercises? = currentUserId()?.let { planDao.get(it) }

    suspend fun activeSessionNow(): SessionEntity? = currentUserId()?.let { workoutDao.activeSession(it) }

    suspend fun setsOf(sessionId: String): List<SetEntity> = workoutDao.setsOf(sessionId)

    // --- Plan -----------------------------------------------------------------------

    /** Descarga el plan vigente y lo guarda en el teléfono. Sin red, se sigue con el guardado. */
    suspend fun refreshPlan(): RefreshResult {
        val uid = currentUserId() ?: return RefreshResult.FAILED
        val dto = try {
            api.myPlan().plan
        } catch (e: IOException) {
            Log.i(TAG, "Sin conexión al descargar el plan", e)
            return RefreshResult.OFFLINE
        } catch (e: HttpException) {
            Log.w(TAG, "No se pudo descargar el plan: ${e.code()}")
            return RefreshResult.FAILED
        }
        if (currentUserId() != uid) return RefreshResult.FAILED // cerró sesión mientras tanto
        val plan = dto?.let {
            PlanEntity(it.id, uid, it.nombre, it.sesionesPorSemana, System.currentTimeMillis())
        }
        val exercises = dto?.ejercicios.orEmpty().map {
            PlanExerciseEntity(
                id = it.id,
                planId = dto!!.id,
                exerciseId = it.exerciseId,
                nombre = it.nombre,
                grupo = it.grupoMuscular,
                equipo = it.equipo,
                orden = it.orden,
                series = it.series,
                reps = it.reps,
                pesoObjetivoKg = it.pesoObjetivoKg?.toDoubleOrNull(),
                ultimaPesoKg = it.ultima?.pesoKg?.toDoubleOrNull(),
                ultimaReps = it.ultima?.reps,
            )
        }
        planDao.replace(plan, exercises)
        return RefreshResult.OK
    }

    // --- Entrenar -------------------------------------------------------------------

    /**
     * Cierra sesiones que quedaron abiertas de otro día (la app se cerró a mitad de rutina):
     * se dan por terminadas a la hora de su última serie.
     */
    suspend fun closeStaleSessions(now: Long = System.currentTimeMillis()) {
        val uid = currentUserId() ?: return
        for (s in workoutDao.openSessions(uid)) {
            if (now - s.iniciadaEn > STALE_AFTER_MS) {
                workoutDao.finish(s.id, workoutDao.lastSetTime(s.id) ?: s.iniciadaEn)
                scheduler.requestSync()
            }
        }
    }

    suspend fun startSession(plan: PlanEntity?): SessionEntity {
        val uid = checkNotNull(currentUserId()) { "Sin sesión iniciada" }
        val session = SessionEntity(
            id = UUID.randomUUID().toString(),
            userId = uid,
            planId = plan?.id,
            planNombre = plan?.nombre,
            iniciadaEn = System.currentTimeMillis(),
            terminadaEn = null,
        )
        workoutDao.insertSession(session)
        return session
    }

    suspend fun logSet(sessionId: String, exerciseId: String, nSerie: Int, pesoKg: Double?, reps: Int): SetEntity {
        val set = SetEntity(
            id = UUID.randomUUID().toString(),
            sessionId = sessionId,
            exerciseId = exerciseId,
            nSerie = nSerie,
            pesoKg = pesoKg,
            reps = reps,
            hechaEn = System.currentTimeMillis(),
        )
        workoutDao.insertSet(set)
        scheduler.requestSync()
        return set
    }

    suspend fun finishSession(sessionId: String) {
        workoutDao.finish(sessionId, System.currentTimeMillis())
        scheduler.requestSync()
    }

    fun requestSync() = scheduler.requestSync()

    /** Envío periódico de respaldo, por si alguno se quedó sin hacer. */
    fun ensurePeriodicSync() = scheduler.ensurePeriodic()

    /**
     * Cierra la sesión sin que haya un envío en curso: así nada de este usuario se manda con
     * el token del siguiente. Lo entrenado sin enviar se queda en el teléfono.
     */
    suspend fun signOut(logout: suspend () -> Unit) = syncMutex.withLock {
        planDao.clear()
        logout()
    }

    /** Series de la sesión que aún no llegaron al servidor. */
    fun pendingSetsOf(sessionId: String): Flow<Int> = workoutDao.observePendingSetsOf(sessionId)

    // --- Sincronización -------------------------------------------------------------

    /**
     * Envía lo pendiente en lotes. Es seguro repetirlo: el servidor guarda por UUID, así que
     * reenviar algo que ya llegó no duplica nada.
     */
    suspend fun syncPending(): SyncResult = syncMutex.withLock {
        repeat(MAX_ROUNDS) {
            val uid = currentUserId() ?: return SyncResult.LOGGED_OUT
            val sessions = workoutDao.pendingSessions(uid, MAX_SESSIONS)
            val sets = workoutDao.pendingSets(uid, sessions.map { it.id }, MAX_SETS)
            if (sessions.isEmpty() && sets.isEmpty()) return SyncResult.DONE

            val response = try {
                api.sync(SyncRequest(sessions.map { it.toDto() }, sets.map { it.toDto() }))
            } catch (e: IOException) {
                Log.i(TAG, "Sin conexión al sincronizar; se reintentará", e)
                return SyncResult.RETRY
            } catch (e: HttpException) {
                Log.w(TAG, "El servidor no aceptó la sincronización: ${e.code()}")
                // Nunca se descarta un lote entero: el servidor rechaza elemento a elemento en
                // `rechazadas`. Un error de todo el lote (5xx, 404, 429…) se reintenta más tarde.
                // Con 401 solo se para si de verdad se cerró la sesión.
                return if (e.code() == 401 && currentUserId() != uid) SyncResult.LOGGED_OUT else SyncResult.RETRY
            }

            val rejected = response.rechazadas.associate { it.id to it.motivo }
            rejected.forEach { (id, motivo) -> Log.w(TAG, "Rechazada $id: $motivo") }
            for (s in sessions) {
                when (s.id) {
                    in response.sesiones -> workoutDao.markSession(s.id, s.version, SyncState.SYNCED)
                    in rejected -> {
                        workoutDao.markSession(s.id, s.version, SyncState.REJECTED)
                        workoutDao.rejectPendingSetsOf(s.id)
                    }
                }
            }
            workoutDao.markSets(sets.map { it.id }.filter { it in response.series }, SyncState.SYNCED)
            workoutDao.markSets(sets.map { it.id }.filter { it in rejected }, SyncState.REJECTED)
        }
        return SyncResult.RETRY // queda más por enviar: WorkManager vuelve a llamar
    }

    private companion object {
        const val TAG = "GymVisual"
        const val MAX_SESSIONS = 100
        const val MAX_SETS = 1000
        const val MAX_ROUNDS = 10
        val STALE_AFTER_MS = TimeUnit.HOURS.toMillis(12)
    }
}

private fun iso(millis: Long): String = Instant.ofEpochMilli(millis).toString()

/** Kilos con dos decimales como texto, que es lo que espera la API. */
private fun kg(value: Double): String =
    BigDecimal.valueOf(value).setScale(2, RoundingMode.HALF_UP).toPlainString()

private fun SessionEntity.toDto() = SessionDto(
    id = id,
    planId = planId,
    iniciadaEn = iso(iniciadaEn),
    terminadaEn = terminadaEn?.let(::iso),
)

private fun SetEntity.toDto() = SetDto(
    id = id,
    sessionId = sessionId,
    exerciseId = exerciseId,
    nSerie = nSerie,
    pesoKg = pesoKg?.let(::kg),
    reps = reps,
    hechaEn = iso(hechaEn),
)
