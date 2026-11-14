package com.gymvisual.app.ui.routine

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gymvisual.app.data.NetworkMonitor
import com.gymvisual.app.data.TrainingRepository
import com.gymvisual.app.data.local.db.PlanWithExercises
import com.gymvisual.app.data.local.db.SyncState
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class RoutineUi(
    val loading: Boolean = true,
    val noPlan: Boolean = false,
    val planName: String = "",
    val exercises: List<ExerciseProgress> = emptyList(),
    val index: Int = 0,
    val restLeft: Int = 0,
    val restMax: Int = REST_SECONDS,
    val finished: Boolean = false,
    val busy: Boolean = false,
    val sessionId: String? = null,
) {
    val current: ExerciseProgress? get() = exercises.getOrNull(index)
    val isLast: Boolean get() = index == exercises.lastIndex
    val next: ExerciseProgress? get() = exercises.getOrNull(index + 1)
    val resting: Boolean get() = restLeft > 0 && current?.allDone == false
}

/**
 * Rutina en curso. Cada serie se guarda en el teléfono al momento (Room) y se envía
 * al servidor en segundo plano; sin señal no se pierde nada.
 */
@OptIn(ExperimentalCoroutinesApi::class)
@HiltViewModel
class RoutineViewModel @Inject constructor(
    private val training: TrainingRepository,
    network: NetworkMonitor,
) : ViewModel() {

    private val _state = MutableStateFlow(RoutineUi())
    val state: StateFlow<RoutineUi> = _state.asStateFlow()

    val online: StateFlow<Boolean> =
        network.isOnline.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), true)

    /** Si la sesión ya llegó al servidor (para el resumen final). */
    val sessionSynced: StateFlow<Boolean> = _state
        .map { it.sessionId }
        .distinctUntilChanged()
        .flatMapLatest { id ->
            if (id == null) {
                flowOf(false)
            } else {
                combine(training.sessionSyncState(id), training.pendingSetsOf(id)) { state, pending ->
                    state == SyncState.SYNCED && pending == 0
                }
            }
        }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), false)

    private var plan: PlanWithExercises? = null
    private var restJob: Job? = null

    init {
        viewModelScope.launch { load() }
    }

    private suspend fun load() {
        training.closeStaleSessions()
        val plan = training.currentPlan()
        this.plan = plan
        if (plan == null || plan.exercises.isEmpty()) {
            _state.update { it.copy(loading = false, noPlan = true) }
            return
        }
        val active = training.activeSessionNow()
        val done = active?.let { training.setsOf(it.id) }.orEmpty().groupBy { it.exerciseId }
        val last = training.lastLocalSets.first().associateBy { it.exerciseId }
        val exercises = plan.ordered.map { row ->
            RoutineLogic.build(row, last[row.exerciseId], done[row.exerciseId].orEmpty())
        }
        val index = exercises.indexOfFirst { !it.allDone }.let { if (it < 0) exercises.lastIndex else it }
        _state.update {
            it.copy(
                loading = false,
                planName = plan.plan.nombre,
                exercises = exercises,
                index = index,
                sessionId = active?.id,
            )
        }
    }

    fun changeKg(up: Boolean) = updateCurrent { RoutineLogic.changeKg(it, if (up) KG_STEP else -KG_STEP) }

    fun changeReps(up: Boolean) = updateCurrent {
        val step = if (it.target.isTime) SECONDS_STEP else REPS_STEP
        RoutineLogic.changeReps(it, if (up) step else -step)
    }

    /** Botón principal: registrar la serie, pasar al siguiente ejercicio o terminar. */
    fun primary() {
        val s = _state.value
        val current = s.current ?: return
        when {
            !current.allDone -> registerSet()
            !s.isLast -> {
                stopRest()
                _state.update { it.copy(index = it.index + 1) }
            }
            else -> finish()
        }
    }

    private fun registerSet() {
        val s = _state.value
        if (s.busy) return
        val progress = s.current ?: return
        val i = progress.current
        if (i < 0) return
        val slot = progress.sets[i]
        _state.update { it.copy(busy = true) }
        viewModelScope.launch {
            val sessionId = s.sessionId ?: training.startSession(plan?.plan).id
            training.logSet(
                sessionId = sessionId,
                exerciseId = progress.exercise.exerciseId,
                nSerie = i + 1,
                pesoKg = RoutineLogic.kgToSave(progress, slot),
                reps = slot.reps,
            )
            val updated = RoutineLogic.markDone(progress, i)
            _state.update {
                it.copy(
                    busy = false,
                    sessionId = sessionId,
                    exercises = it.exercises.toMutableList().also { list -> list[it.index] = updated },
                )
            }
            if (!updated.allDone) startRest(REST_SECONDS) else stopRest()
        }
    }

    private fun finish() {
        stopRest()
        val sessionId = _state.value.sessionId
        _state.update { it.copy(finished = true) }
        if (sessionId != null) viewModelScope.launch { training.finishSession(sessionId) }
    }

    fun addRest() = _state.update {
        val left = it.restLeft + REST_EXTRA_SECONDS
        it.copy(restLeft = left, restMax = maxOf(it.restMax, left))
    }.also { if (restJob?.isActive != true) tick() }

    fun skipRest() = stopRest()

    private fun startRest(seconds: Int) {
        _state.update { it.copy(restLeft = seconds, restMax = seconds) }
        tick()
    }

    private fun tick() {
        restJob?.cancel()
        restJob = viewModelScope.launch {
            while (_state.value.restLeft > 0) {
                delay(1_000)
                _state.update { it.copy(restLeft = (it.restLeft - 1).coerceAtLeast(0)) }
            }
        }
    }

    private fun stopRest() {
        restJob?.cancel()
        _state.update { it.copy(restLeft = 0) }
    }

    private fun updateCurrent(change: (ExerciseProgress) -> ExerciseProgress) = _state.update { s ->
        val current = s.current ?: return@update s
        s.copy(exercises = s.exercises.toMutableList().also { it[s.index] = change(current) })
    }
}
