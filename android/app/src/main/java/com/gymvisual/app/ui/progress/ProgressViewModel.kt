package com.gymvisual.app.ui.progress

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gymvisual.app.data.ProgressRepository
import com.gymvisual.app.data.remote.ProgressDto
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ProgressUi(
    val loading: Boolean = true,
    val progress: ProgressDto? = null,
    /** false si se muestra lo guardado porque no hubo conexión. */
    val fresh: Boolean = true,
    val selected: Int = 0,
)

/** Línea de la gráfica: puntos normalizados (x e y de 0 a 1) y los valores extremos. */
data class Chart(val points: List<Pair<Float, Float>>, val low: Double, val high: Double)

/** Prepara la gráfica de la mejor marca semanal. Null si no hay ningún dato. */
fun chartOf(values: List<Double?>): Chart? {
    val known = values.filterNotNull()
    if (known.isEmpty()) return null
    val low = known.min()
    val high = known.max().let { if (it == low) low + 1 else it }
    val last = (values.size - 1).coerceAtLeast(1)
    val points = values.mapIndexedNotNull { i, v ->
        v?.let { (i / last.toFloat()) to ((it - low) / (high - low)).toFloat() }
    }
    return Chart(points, low, high)
}

@HiltViewModel
class ProgressViewModel @Inject constructor(private val repo: ProgressRepository) : ViewModel() {

    private val _state = MutableStateFlow(ProgressUi())
    val state: StateFlow<ProgressUi> = _state.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true) }
            val result = repo.progress()
            _state.update {
                val count = result.progress?.ejercicios?.size ?: 0
                it.copy(
                    loading = false,
                    progress = result.progress,
                    fresh = result.fresh,
                    selected = it.selected.coerceIn(0, (count - 1).coerceAtLeast(0)),
                )
            }
        }
    }

    fun select(index: Int) = _state.update { it.copy(selected = index) }
}
