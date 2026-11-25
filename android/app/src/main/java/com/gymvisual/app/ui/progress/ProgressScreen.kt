package com.gymvisual.app.ui.progress

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.lifecycle.viewmodel.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gymvisual.app.data.remote.ExerciseProgressDto
import com.gymvisual.app.data.remote.ProgressDto
import com.gymvisual.app.ui.routine.formatKg
import com.gymvisual.app.ui.theme.GvLine
import com.gymvisual.app.ui.theme.GvWarning
import com.gymvisual.app.ui.theme.SpaceGrotesk

private val BarIdle = Color(0xFF4A515C)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ProgressScreen(viewModel: ProgressViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val p = state.progress

    PullToRefreshBox(isRefreshing = state.loading && p != null, onRefresh = viewModel::refresh, modifier = Modifier.fillMaxSize()) {
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 24.dp),
            verticalArrangement = Arrangement.spacedBy(18.dp),
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("Tu progreso", Modifier.semantics { heading() }, style = MaterialTheme.typography.headlineLarge)
                Text("Últimas 8 semanas", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            when {
                p == null && state.loading -> Box(Modifier.fillMaxWidth().padding(40.dp), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator()
                }
                p == null -> Message("Necesitas conexión la primera vez para ver tu progreso. Desliza hacia abajo para reintentar.")
                else -> {
                    if (!state.fresh) {
                        Text(
                            "Sin conexión · se muestra tu progreso guardado",
                            Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                            style = MaterialTheme.typography.labelMedium,
                            color = GvWarning,
                        )
                    }
                    Kpis(p)
                    if (p.ejercicios.isNotEmpty()) BestCard(p, state.selected, viewModel::select)
                    WeeksCard(p)
                }
            }
        }
    }
}

@Composable
private fun Message(text: String) {
    Text(
        text,
        Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(MaterialTheme.colorScheme.surface).padding(18.dp),
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

@Composable
private fun Kpis(p: ProgressDto) {
    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Kpi(
            "Sesiones este mes", p.sesionesMes.toString(), if (p.objetivoMes > 0) " / ${p.objetivoMes}" else "",
            spoken = "Sesiones este mes: ${p.sesionesMes}" + if (p.objetivoMes > 0) " de ${p.objetivoMes}" else "",
            modifier = Modifier.weight(1f),
        )
        Kpi(
            "Adherencia al plan", p.adherencia?.toString() ?: "—", if (p.adherencia != null) " %" else "",
            spoken = "Adherencia al plan: " + (p.adherencia?.let { "$it por ciento" } ?: "sin datos"),
            modifier = Modifier.weight(1f),
        )
    }
}

@Composable
private fun Kpi(label: String, value: String, suffix: String, spoken: String, modifier: Modifier) {
    Column(
        modifier.clip(RoundedCornerShape(16.dp)).background(MaterialTheme.colorScheme.surface).padding(16.dp)
            .clearAndSetSemantics { contentDescription = spoken },
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text(label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Row(verticalAlignment = Alignment.Bottom) {
            Text(value, fontFamily = SpaceGrotesk, fontWeight = FontWeight.Bold, fontSize = 30.sp, lineHeight = 30.sp)
            Text(suffix, Modifier.padding(bottom = 3.dp), style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun BestCard(p: ProgressDto, selected: Int, onSelect: (Int) -> Unit) {
    val e = p.ejercicios[selected]
    val accent = MaterialTheme.colorScheme.primary
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(MaterialTheme.colorScheme.surface).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Row(Modifier.horizontalScroll(rememberScrollState()).selectableGroup(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            p.ejercicios.forEachIndexed { i, x ->
                val on = i == selected
                Text(
                    x.nombre,
                    Modifier.clip(RoundedCornerShape(10.dp))
                        .background(if (on) GvLine else Color.Transparent)
                        .selectable(selected = on, role = Role.Tab, onClick = { onSelect(i) })
                        .heightIn(min = 48.dp)
                        .padding(horizontal = 14.dp, vertical = 14.dp),
                    style = MaterialTheme.typography.labelLarge,
                    color = if (on) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        Row(verticalAlignment = Alignment.Bottom) {
            Column(Modifier.weight(1f).semantics(mergeDescendants = true) {}, verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text("Mejor marca", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(
                    e.mejorKg?.toDoubleOrNull()?.let { "${formatKg(it)} kg" } ?: "Sin datos",
                    fontFamily = SpaceGrotesk, fontWeight = FontWeight.Bold, fontSize = 28.sp,
                )
            }
            e.gananciaKg?.toDoubleOrNull()?.let { gain ->
                val sign = if (gain >= 0) "+" else "−"
                Text(
                    "$sign${formatKg(kotlin.math.abs(gain))} kg",
                    Modifier.semantics {
                        contentDescription = (if (gain >= 0) "Has ganado " else "Has perdido ") +
                            "${formatKg(kotlin.math.abs(gain))} kg en estas semanas"
                    }.clip(RoundedCornerShape(999.dp)).background(accent.copy(alpha = 0.14f)).padding(horizontal = 10.dp, vertical = 6.dp),
                    style = MaterialTheme.typography.labelLarge,
                    color = accent,
                )
            }
        }
        LineChart(e)
    }
}

@Composable
private fun LineChart(e: ExerciseProgressDto) {
    val chart = chartOf(e.semanas.map { it.mejorKg?.toDoubleOrNull() })
    if (chart == null) {
        Text(
            "Aún no hay series con peso de este ejercicio en las últimas 8 semanas.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        return
    }
    val accent = MaterialTheme.colorScheme.primary
    val description = chartDescription(e.nombre, e.semanas.map { it.mejorKg?.toDoubleOrNull() })
    // Toda la gráfica (ejes incluidos) es un solo elemento con su descripción textual.
    Row(Modifier.clearAndSetSemantics { contentDescription = description }) {
        // El eje crece con el tamaño de letra en lugar de cortar las cifras.
        Column(Modifier.widthIn(min = 40.dp).height(130.dp).padding(end = 4.dp), verticalArrangement = Arrangement.SpaceBetween) {
            listOf(chart.high, (chart.high + chart.low) / 2, chart.low).forEach {
                Text(formatKg(it), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
            }
        }
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Canvas(Modifier.fillMaxWidth().height(130.dp)) {
                val pad = 8.dp.toPx()
                fun at(p: Pair<Float, Float>) = Offset(p.first * size.width, pad + (1 - p.second) * (size.height - 2 * pad))
                listOf(0f, 0.5f, 1f).forEach { y ->
                    val yy = pad + y * (size.height - 2 * pad)
                    drawLine(GvLine, Offset(0f, yy), Offset(size.width, yy), strokeWidth = 1.dp.toPx())
                }
                val pts = chart.points.map(::at)
                val line = Path().apply { pts.forEachIndexed { i, o -> if (i == 0) moveTo(o.x, o.y) else lineTo(o.x, o.y) } }
                val area = Path().apply {
                    addPath(line)
                    lineTo(pts.last().x, size.height)
                    lineTo(pts.first().x, size.height)
                    close()
                }
                drawPath(area, Brush.verticalGradient(listOf(accent.copy(alpha = 0.25f), Color.Transparent)))
                drawPath(line, accent, style = Stroke(3.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
                pts.forEach { drawCircle(accent, radius = 3.5.dp.toPx(), center = it) }
            }
            Row {
                Text("Sem 1", Modifier.weight(1f), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text("Sem ${e.semanas.size}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun WeeksCard(p: ProgressDto) {
    val accent = MaterialTheme.colorScheme.primary
    val weeks = p.semanas.takeLast(4)
    val target = p.objetivoSemana.coerceAtLeast(1)
    val top = maxOf(target, weeks.maxOfOrNull { it.sesiones } ?: 0)
    val first = p.semanas.size - weeks.size + 1
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(MaterialTheme.colorScheme.surface).padding(18.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Row(verticalAlignment = Alignment.Bottom) {
            Text("Asistencia por semana", Modifier.weight(1f).semantics { heading() }, fontFamily = SpaceGrotesk, fontWeight = FontWeight.SemiBold, fontSize = 17.sp)
            if (p.objetivoSemana > 0) {
                Text("meta: ${p.objetivoSemana} sesiones", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        Row(Modifier.fillMaxWidth().heightIn(min = 130.dp), horizontalArrangement = Arrangement.SpaceEvenly, verticalAlignment = Alignment.Bottom) {
            weeks.forEachIndexed { i, w ->
                val label = "Sem ${first + i}"
                val goal = if (p.objetivoSemana > 0) " de ${p.objetivoSemana}" else ""
                val spoken = "Semana ${first + i}: ${w.sesiones}$goal " + if (w.sesiones == 1 && goal.isEmpty()) "sesión" else "sesiones"
                Column(
                    Modifier.clearAndSetSemantics { contentDescription = spoken },
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Text(w.sesiones.toString(), fontFamily = SpaceGrotesk, fontWeight = FontWeight.SemiBold)
                    Box(
                        Modifier.width(28.dp).height((80f * w.sesiones / top).dp.coerceAtLeast(4.dp))
                            .clip(RoundedCornerShape(topStart = 6.dp, topEnd = 6.dp, bottomStart = 2.dp, bottomEnd = 2.dp))
                            .background(if (p.objetivoSemana > 0 && w.sesiones >= p.objetivoSemana) accent else BarIdle),
                    )
                    Text(label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}
