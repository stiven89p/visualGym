package com.gymvisual.app.ui.routine

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.lifecycle.viewmodel.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gymvisual.app.ui.components.GvIcons
import com.gymvisual.app.ui.theme.GvLine
import com.gymvisual.app.ui.theme.SpaceGrotesk

private val WarnBg = Color(0xFF2A2416)
private val WarnText = Color(0xFFF3DDA6)
private val StepBorder = Color(0xFF3A414B)

@Composable
fun RoutineScreen(
    onClose: () -> Unit,
    onSeeProgress: () -> Unit,
    viewModel: RoutineViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val online by viewModel.online.collectAsStateWithLifecycle()
    val synced by viewModel.sessionSynced.collectAsStateWithLifecycle()

    Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).safeDrawingPadding()) {
        when {
            state.loading -> CircularProgressIndicator(Modifier.align(Alignment.Center))
            state.noPlan -> NoPlan(onClose)
            state.finished -> Finished(state, synced, onSeeProgress, onClose)
            else -> Working(state, online, viewModel, onClose)
        }
    }
}

@Composable
private fun NoPlan(onClose: () -> Unit) {
    Column(
        Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
    ) {
        Text("Todavía no tienes rutina", Modifier.semantics { heading() }, style = MaterialTheme.typography.headlineMedium)
        Text(
            "Cuando tu entrenador te asigne un plan, aparecerá aquí. Necesitas conexión la primera vez para descargarlo.",
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Button(onClick = onClose, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp), shape = RoundedCornerShape(16.dp)) {
            Text("Volver a Hoy")
        }
    }
}

@Composable
private fun Working(state: RoutineUi, online: Boolean, vm: RoutineViewModel, onClose: () -> Unit) {
    val ex = state.current ?: return
    val accent = MaterialTheme.colorScheme.primary
    val cur = ex.current
    val edit = if (cur >= 0) ex.sets[cur] else ex.sets.last()

    Column(Modifier.fillMaxSize()) {
        Column(
            Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 14.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            // Barra superior
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = onClose) {
                    Icon(GvIcons.Back, contentDescription = "Volver a Hoy (la rutina queda guardada)")
                }
                Text(
                    "${state.planName} · ${state.index + 1} de ${state.exercises.size}",
                    modifier = Modifier.weight(1f),
                    textAlign = TextAlign.Center,
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.width(48.dp))
            }

            // Progreso por ejercicio
            // Decorativa: la barra superior ya dice "n de m"; ocultarla evita leer cada barra.
            Row(Modifier.clearAndSetSemantics {}, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                state.exercises.forEachIndexed { j, e ->
                    val fraction = when {
                        j < state.index -> 1f
                        j == state.index -> e.doneCount / e.sets.size.toFloat()
                        else -> 0f
                    }
                    LinearProgressIndicator(
                        progress = { fraction },
                        modifier = Modifier.weight(1f).height(4.dp).clip(RoundedCornerShape(2.dp)),
                        color = accent,
                        trackColor = GvLine,
                        gapSize = 0.dp,
                        drawStopIndicator = {},
                    )
                }
            }

            if (!online) OfflineBanner()

            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    "${ex.exercise.grupo} · ${ex.exercise.equipo}".uppercase(),
                    style = MaterialTheme.typography.labelMedium.copy(letterSpacing = 1.sp),
                    color = accent,
                )
                Text(
                    ex.exercise.nombre,
                    modifier = Modifier.semantics { heading() },
                    style = MaterialTheme.typography.headlineLarge,
                )
                Text(
                    buildString {
                        append("Objetivo ${ex.exercise.series} × ${ex.exercise.reps}")
                        ex.exercise.pesoObjetivoKg?.let { append(" · ${formatKg(it)} kg") }
                        ex.lastText?.let { append(" · Última vez $it") }
                    },
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            // Tarjeta de peso y repeticiones
            Column(
                Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp))
                    .background(MaterialTheme.colorScheme.surface).padding(18.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                Text(
                    if (ex.allDone) "Ejercicio completo" else "Serie ${cur + 1} de ${ex.sets.size}",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                    Stepper(
                        value = formatKg(edit.kg),
                        unit = if (ex.bodyweight) "kg de lastre" else "kg",
                        enabled = !ex.allDone,
                        minusLabel = "Bajar 2,5 kg",
                        plusLabel = "Subir 2,5 kg",
                        onMinus = { vm.changeKg(up = false) },
                        onPlus = { vm.changeKg(up = true) },
                        modifier = Modifier.weight(1f),
                    )
                    Stepper(
                        value = edit.reps.toString(),
                        unit = if (ex.target.isTime) "segundos" else "reps",
                        enabled = !ex.allDone,
                        minusLabel = if (ex.target.isTime) "5 segundos menos" else "Una repetición menos",
                        plusLabel = if (ex.target.isTime) "5 segundos más" else "Una repetición más",
                        onMinus = { vm.changeReps(up = false) },
                        onPlus = { vm.changeReps(up = true) },
                        modifier = Modifier.weight(1f),
                    )
                }
            }

            if (state.resting) RestTimer(state, vm)

            // Series
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                ex.sets.forEachIndexed { j, s ->
                    val active = j == cur
                    val unit = if (ex.target.isTime) " s" else ""
                    val weight = if (ex.bodyweight && s.kg == 0.0) "Peso corporal" else "${formatKg(s.kg)} kg"
                    val status = if (s.done) "hecha" else if (active) "la siguiente" else "pendiente"
                    val reps = if (ex.target.isTime) spokenDuration(s.reps) else "${s.reps} repeticiones"
                    Row(
                        Modifier.fillMaxWidth().heightIn(min = 48.dp)
                            .clearAndSetSemantics { contentDescription = "Serie ${j + 1}: $weight, $reps, $status" }
                            .clip(RoundedCornerShape(12.dp))
                            .background(if (active) MaterialTheme.colorScheme.surfaceVariant else if (s.done) MaterialTheme.colorScheme.surface else Color.Transparent)
                            .border(1.dp, if (active) accent else if (s.done) Color.Transparent else GvLine, RoundedCornerShape(12.dp))
                            .padding(horizontal = 14.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text("Serie ${j + 1}", Modifier.widthIn(min = 64.dp).padding(end = 8.dp), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(
                            "$weight × ${s.reps}$unit",
                            Modifier.weight(1f),
                            style = MaterialTheme.typography.bodyLarge,
                            color = if (s.done || active) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Text(
                            if (s.done) "Hecha" else if (active) "Ahora" else "",
                            style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.SemiBold),
                            color = if (s.done) accent else MaterialTheme.colorScheme.onSurface,
                        )
                    }
                }
            }
        }

        // Botón principal
        Column(Modifier.padding(start = 20.dp, end = 20.dp, top = 10.dp, bottom = 20.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                if (state.isLast) "Último ejercicio de la rutina" else "Sigue: ${state.next?.exercise?.nombre}",
                modifier = Modifier.fillMaxWidth(),
                textAlign = TextAlign.Center,
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Button(
                onClick = vm::primary,
                enabled = !state.busy,
                modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
                shape = RoundedCornerShape(16.dp),
            ) {
                Text(
                    when {
                        !ex.allDone -> "Registrar serie ${cur + 1}"
                        state.isLast -> "Terminar rutina"
                        else -> "Siguiente ejercicio"
                    },
                    style = MaterialTheme.typography.labelLarge,
                )
            }
        }
    }
}

@Composable
private fun OfflineBanner() {
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(WarnBg)
            .padding(horizontal = 12.dp, vertical = 10.dp)
            .semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(GvIcons.CloudOff, contentDescription = null, tint = WarnText, modifier = Modifier.size(18.dp))
        Text("Sin conexión · tus series se guardan en el teléfono", style = MaterialTheme.typography.labelMedium, color = WarnText)
    }
}

@Composable
private fun Stepper(
    value: String,
    unit: String,
    enabled: Boolean,
    minusLabel: String,
    plusLabel: String,
    onMinus: () -> Unit,
    onPlus: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row(
            Modifier.semantics(mergeDescendants = true) {},
            verticalAlignment = Alignment.Bottom,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Text(value, fontFamily = SpaceGrotesk, fontWeight = FontWeight.Bold, fontSize = 44.sp, lineHeight = 44.sp)
            Text(unit, Modifier.padding(bottom = 6.dp), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            StepButton(GvIcons.Minus, minusLabel, enabled, onMinus, Modifier.weight(1f))
            StepButton(GvIcons.Plus, plusLabel, enabled, onPlus, Modifier.weight(1f))
        }
    }
}

@Composable
private fun StepButton(icon: ImageVector, label: String, enabled: Boolean, onClick: () -> Unit, modifier: Modifier) {
    OutlinedButton(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier.heightIn(min = 48.dp).semantics { contentDescription = label },
        shape = RoundedCornerShape(12.dp),
        border = androidx.compose.foundation.BorderStroke(1.dp, StepBorder),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(0.dp),
    ) {
        Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.onSurface)
    }
}

@Composable
private fun RestTimer(state: RoutineUi, vm: RoutineViewModel) {
    val mm = state.restLeft / 60
    val ss = state.restLeft % 60
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(MaterialTheme.colorScheme.surfaceVariant).padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("Descanso", Modifier.clearAndSetSemantics {}, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.width(10.dp))
            // El lector anuncia el descanso al empezar y luego cada 15 s, no cada segundo.
            Text(
                "%d:%02d".format(mm, ss),
                Modifier.weight(1f).semantics {
                    contentDescription = restAnnouncement(state.restLeft)
                    liveRegion = LiveRegionMode.Polite
                },
                fontFamily = SpaceGrotesk,
                fontWeight = FontWeight.Bold,
                fontSize = 26.sp,
            )
            FilledTonalButton(
                onClick = vm::addRest,
                modifier = Modifier.heightIn(min = 48.dp).semantics { contentDescription = "Añadir 15 segundos de descanso" },
                shape = RoundedCornerShape(10.dp),
            ) { Text("+15 s") }
            Spacer(Modifier.width(8.dp))
            FilledTonalButton(
                onClick = vm::skipRest,
                modifier = Modifier.heightIn(min = 48.dp).semantics { contentDescription = "Saltar descanso" },
                shape = RoundedCornerShape(10.dp),
            ) { Text("Saltar") }
        }
        LinearProgressIndicator(
            progress = { state.restLeft / state.restMax.toFloat() },
            modifier = Modifier.clearAndSetSemantics {}.fillMaxWidth().height(4.dp).clip(RoundedCornerShape(2.dp)),
            color = MaterialTheme.colorScheme.primary,
            trackColor = Color(0xFF2E343D),
            gapSize = 0.dp,
            drawStopIndicator = {},
        )
    }
}

@Composable
private fun Finished(state: RoutineUi, synced: Boolean, onSeeProgress: () -> Unit, onClose: () -> Unit) {
    val (sets, volume) = RoutineLogic.totals(state.exercises)
    Column(
        Modifier.fillMaxSize().padding(horizontal = 24.dp, vertical = 28.dp),
        verticalArrangement = Arrangement.SpaceBetween,
    ) {
        Column(Modifier.padding(top = 40.dp), verticalArrangement = Arrangement.spacedBy(24.dp)) {
            Box(
                Modifier.size(64.dp).clip(CircleShape).background(MaterialTheme.colorScheme.primary),
                contentAlignment = Alignment.Center,
            ) {
                Icon(GvIcons.Check, contentDescription = null, tint = MaterialTheme.colorScheme.onPrimary, modifier = Modifier.size(32.dp))
            }
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Rutina terminada", Modifier.semantics { heading() }, style = MaterialTheme.typography.headlineLarge)
                Text(
                    "${state.planName} · ${state.exercises.size} ejercicios",
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Stat("Series", sets.toString(), null, Modifier.weight(1f))
                Stat("Volumen", formatThousands(volume), "kg", Modifier.weight(1f))
            }
            Text(
                if (synced) {
                    "Enviada a tu entrenador."
                } else {
                    "Guardada en el teléfono. Se enviará a tu entrenador cuando vuelva la señal."
                },
                modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                style = MaterialTheme.typography.bodyMedium,
                color = if (synced) MaterialTheme.colorScheme.primary else WarnText,
            )
        }
        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Button(onClick = onSeeProgress, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp), shape = RoundedCornerShape(16.dp)) {
                Text("Ver mi progreso")
            }
            OutlinedButton(onClick = onClose, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp), shape = RoundedCornerShape(16.dp)) {
                Text("Volver a Hoy", color = MaterialTheme.colorScheme.onSurface)
            }
        }
    }
}

@Composable
private fun Stat(label: String, value: String, unit: String?, modifier: Modifier) {
    Column(
        modifier.clip(RoundedCornerShape(16.dp)).background(MaterialTheme.colorScheme.surface).padding(16.dp)
            .semantics(mergeDescendants = true) {},
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text(label, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Row(verticalAlignment = Alignment.Bottom) {
            Text(value, fontFamily = SpaceGrotesk, fontWeight = FontWeight.Bold, fontSize = 32.sp, lineHeight = 32.sp)
            unit?.let {
                Text(" $it", Modifier.padding(bottom = 3.dp), style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}
