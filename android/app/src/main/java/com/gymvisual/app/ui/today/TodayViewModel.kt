package com.gymvisual.app.ui.today

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gymvisual.app.data.AuthRepository
import com.gymvisual.app.data.NetworkMonitor
import com.gymvisual.app.data.ProgressRepository
import com.gymvisual.app.data.RefreshResult
import com.gymvisual.app.data.SyncResult
import com.gymvisual.app.data.TrainingRepository
import com.gymvisual.app.data.local.db.PlanWithExercises
import dagger.hilt.android.lifecycle.HiltViewModel
import java.time.DayOfWeek
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.temporal.TemporalAdjusters
import java.util.Locale
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

enum class DayState { DONE, TODAY, REST }

data class DayUi(val label: String, val name: String, val state: DayState)

data class TodayUi(
    val dateText: String = "",
    val plan: PlanWithExercises? = null,
    val planLoaded: Boolean = false,
    val days: List<DayUi> = emptyList(),
    val doneThisWeek: Int = 0,
    val hasActiveSession: Boolean = false,
    val pending: Int = 0,
    val online: Boolean = true,
    val refreshing: Boolean = false,
    val refreshFailed: Boolean = false,
)

@HiltViewModel
class TodayViewModel @Inject constructor(
    private val training: TrainingRepository,
    private val progress: ProgressRepository,
    private val auth: AuthRepository,
    network: NetworkMonitor,
) : ViewModel() {

    private val zone = ZoneId.systemDefault()
    private val today = LocalDate.now(zone)
    private val monday = today.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY))

    private val refreshing = MutableStateFlow(false)
    private val refreshFailed = MutableStateFlow(false)
    private val planLoaded = MutableStateFlow(false)
    /** Días con sesión esta semana según el servidor (lo hecho desde cualquier teléfono). */
    private val serverDays = MutableStateFlow<Set<LocalDate>>(emptySet())

    private val week = combine(
        training.sessionStartsSince(monday.atStartOfDay(zone).toInstant().toEpochMilli()),
        serverDays,
    ) { starts, server ->
        starts.map { Instant.ofEpochMilli(it).atZone(zone).toLocalDate() }.toSet() + server
    }

    val state: StateFlow<TodayUi> = combine(
        combine(training.plan, planLoaded, refreshing, refreshFailed) { plan, loaded, busy, failed ->
            PlanPart(plan, loaded || plan != null, busy, failed)
        },
        week,
        training.activeSession,
        training.pendingCount,
        network.isOnline,
    ) { planPart, trainedDays, active, pending, online ->
        TodayUi(
            dateText = DATE.format(today).replaceFirstChar { it.titlecase(ES) },
            plan = planPart.plan,
            planLoaded = planPart.loaded,
            days = (0..6).map { i ->
                val day = monday.plusDays(i.toLong())
                DayUi(
                    label = LETTERS[i],
                    name = DAY_NAME.format(day).replaceFirstChar { it.titlecase(ES) },
                    state = when {
                        day in trainedDays -> DayState.DONE
                        day == today -> DayState.TODAY
                        else -> DayState.REST
                    },
                )
            },
            doneThisWeek = trainedDays.count { !it.isBefore(monday) },
            hasActiveSession = active != null,
            pending = pending,
            online = online,
            refreshing = planPart.refreshing,
            refreshFailed = planPart.failed,
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), TodayUi())

    init {
        viewModelScope.launch { training.closeStaleSessions() }
        refresh()
        training.requestSync()
        training.ensurePeriodicSync()
    }

    /** Vuelve a descargar el plan y la marca del gimnasio (y envía lo pendiente). */
    fun refresh() {
        if (refreshing.value) return
        // La marca va aparte: si falla, la pantalla sigue con la guardada.
        viewModelScope.launch { auth.refreshBranding() }
        viewModelScope.launch {
            refreshing.value = true
            val result = training.refreshPlan()
            // Con la app abierta se envía ya, sin esperar a WorkManager: tras varios fallos su
            // reintento puede quedar a horas vista y los envíos nuevos se ponen detrás de él.
            val synced = result == RefreshResult.OK && training.syncPending() == SyncResult.DONE
            progress.trainedDaysThisWeek()?.let { days -> serverDays.value = days }
            refreshFailed.value = result != RefreshResult.OK
            planLoaded.value = true
            refreshing.value = false
            if (!synced) training.requestSync()
        }
    }

    private data class PlanPart(
        val plan: PlanWithExercises?,
        val loaded: Boolean,
        val refreshing: Boolean,
        val failed: Boolean,
    )

    private companion object {
        val ES: Locale = Locale.forLanguageTag("es")
        val DATE: DateTimeFormatter = DateTimeFormatter.ofPattern("EEEE d 'de' MMMM", ES)
        val DAY_NAME: DateTimeFormatter = DateTimeFormatter.ofPattern("EEEE", ES)
        val LETTERS = listOf("L", "M", "X", "J", "V", "S", "D")
    }
}
