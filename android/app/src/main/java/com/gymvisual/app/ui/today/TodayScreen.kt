package com.gymvisual.app.ui.today

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.LiveRegionMode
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
import com.gymvisual.app.data.local.db.PlanWithExercises
import com.gymvisual.app.data.remote.GymBranding
import com.gymvisual.app.data.remote.Me
import com.gymvisual.app.ui.components.GymLogo
import com.gymvisual.app.ui.components.GvIcons
import com.gymvisual.app.ui.routine.RoutineLogic
import com.gymvisual.app.ui.routine.formatKg
import com.gymvisual.app.ui.theme.GvSurfaceRaised
import com.gymvisual.app.ui.theme.GvWarning
import com.gymvisual.app.ui.theme.SpaceGrotesk

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TodayScreen(
    me: Me,
    gym: GymBranding,
    onStartRoutine: () -> Unit,
    onLogout: () -> Unit,
    viewModel: TodayViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    PullToRefreshBox(
        isRefreshing = state.refreshing,
        onRefresh = viewModel::refresh,
        modifier = Modifier.fillMaxSize(),
    ) {
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 24.dp),
            verticalArrangement = Arrangement.spacedBy(20.dp),
        ) {
            Header(gym, state, onLogout)

            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(state.dateText, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(
                    "Hola, ${me.nombre.substringBefore(' ')}",
                    Modifier.semantics { heading() },
                    style = MaterialTheme.typography.headlineLarge,
                )
            }

            val plan = state.plan
            when {
                plan != null && plan.exercises.isNotEmpty() -> {
                    RoutineCard(plan, state.hasActiveSession, onStartRoutine)
                    WeekCard(state, plan.plan.sesionesPorSemana)
                    UpNext(plan)
                }
                state.planLoaded -> NoPlanCard(state, viewModel::refresh)
            }
        }
    }
}

@Composable
private fun Header(gym: GymBranding, state: TodayUi, onLogout: () -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        GymLogo(gym, size = 36.dp, corner = 10.dp)
        Text(
            gym.nombre,
            Modifier.weight(1f).padding(start = 10.dp),
            fontFamily = SpaceGrotesk,
            fontWeight = FontWeight.SemiBold,
            fontSize = 15.sp,
        )
        SyncChip(state)
        IconButton(onClick = onLogout) {
            Icon(GvIcons.Logout, contentDescription = "Cerrar sesión", tint = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

/** "Al día" o cuántas series/sesiones faltan por enviar al servidor. */
@Composable
private fun SyncChip(state: TodayUi) {
    val upToDate = state.pending == 0
    val text = when {
        upToDate -> "Al día"
        !state.online -> "Sin conexión · ${state.pending} por enviar"
        else -> "${state.pending} por enviar"
    }
    val spoken = when {
        upToDate -> "Sincronización: al día"
        !state.online -> "Sin conexión. ${state.pending} registros por enviar"
        else -> "${state.pending} registros por enviar"
    }
    val color = if (upToDate) MaterialTheme.colorScheme.primary else GvWarning
    Row(
        Modifier.clip(RoundedCornerShape(999.dp)).background(color.copy(alpha = 0.16f)).padding(horizontal = 10.dp, vertical = 6.dp)
            .clearAndSetSemantics {
                contentDescription = spoken
                liveRegion = LiveRegionMode.Polite
            },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Icon(if (state.online) GvIcons.Sync else GvIcons.CloudOff, contentDescription = null, tint = color, modifier = Modifier.size(14.dp))
        Text(text, style = MaterialTheme.typography.labelMedium, color = color)
    }
}

@Composable
private fun RoutineCard(plan: PlanWithExercises, active: Boolean, onStart: () -> Unit) {
    val onAccent = MaterialTheme.colorScheme.onPrimary
    val minutes = RoutineLogic.estimatedMinutes(plan.exercises)
    Box(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(24.dp)).background(MaterialTheme.colorScheme.primary),
    ) {
        Canvas(Modifier.size(220.dp).align(Alignment.TopEnd).offset(x = 70.dp, y = (-70).dp)) {
            listOf(100f, 70f, 40f).forEach { r ->
                drawCircle(onAccent.copy(alpha = 0.12f), radius = r.dp.toPx(), style = Stroke(2.dp.toPx()))
            }
        }
        Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(18.dp)) {
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(
                    if (active) "RUTINA EN CURSO" else "RUTINA DE HOY",
                    style = MaterialTheme.typography.labelMedium.copy(letterSpacing = 1.sp, fontWeight = FontWeight.SemiBold),
                    color = onAccent,
                )
                Text(plan.plan.nombre, Modifier.semantics { heading() }, fontFamily = SpaceGrotesk, fontWeight = FontWeight.Bold, fontSize = 28.sp, color = onAccent)
                Text(
                    "${plan.exercises.size} ejercicios · $minutes min",
                    style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.Medium),
                    color = onAccent.copy(alpha = 0.8f),
                )
            }
            Button(
                onClick = onStart,
                modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
                shape = RoundedCornerShape(14.dp),
                colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.background, contentColor = MaterialTheme.colorScheme.onBackground),
            ) {
                Text(if (active) "Continuar rutina" else "Empezar rutina", style = MaterialTheme.typography.labelLarge)
            }
        }
    }
}

@Composable
private fun WeekCard(state: TodayUi, target: Int) {
    val accent = MaterialTheme.colorScheme.primary
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(MaterialTheme.colorScheme.surface).padding(18.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Row(verticalAlignment = Alignment.Bottom) {
            Text("Esta semana", Modifier.weight(1f).semantics { heading() }, fontFamily = SpaceGrotesk, fontWeight = FontWeight.SemiBold, fontSize = 17.sp)
            Text("${state.doneThisWeek} de $target sesiones", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            state.days.forEach { d ->
                val description = d.name + ": " + when (d.state) {
                    DayState.DONE -> "entrenaste"
                    DayState.TODAY -> "hoy"
                    DayState.REST -> "sin sesión"
                }
                Column(
                    Modifier.semantics(mergeDescendants = true) { contentDescription = description },
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Text(d.label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    val shape = CircleShape
                    val base = Modifier.size(32.dp).clip(shape)
                    Box(
                        when (d.state) {
                            DayState.DONE -> base.background(accent)
                            DayState.TODAY -> base.border(2.dp, accent, shape)
                            DayState.REST -> base.background(GvSurfaceRaised)
                        },
                        contentAlignment = Alignment.Center,
                    ) {
                        if (d.state == DayState.DONE) {
                            Icon(GvIcons.Check, contentDescription = null, tint = MaterialTheme.colorScheme.onPrimary, modifier = Modifier.size(16.dp))
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun UpNext(plan: PlanWithExercises) {
    val rows = plan.ordered
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row(verticalAlignment = Alignment.Bottom) {
            Text("Lo que viene hoy", Modifier.weight(1f).semantics { heading() }, fontFamily = SpaceGrotesk, fontWeight = FontWeight.SemiBold, fontSize = 17.sp)
            Text("${rows.size} ejercicios", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        rows.forEach { r ->
            val weight = r.pesoObjetivoKg?.let { "${formatKg(it)} kg" } ?: "peso corporal"
            val spoken = "Ejercicio ${r.orden}: ${r.nombre}, ${r.grupo}, ${r.equipo}. ${r.series} series de ${r.reps}, $weight"
            Row(
                Modifier.fillMaxWidth().clearAndSetSemantics { contentDescription = spoken }
                    .clip(RoundedCornerShape(16.dp)).background(MaterialTheme.colorScheme.surface).padding(14.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Box(
                    Modifier.size(36.dp).clip(RoundedCornerShape(10.dp)).background(MaterialTheme.colorScheme.primary.copy(alpha = 0.16f)),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(r.orden.toString(), fontFamily = SpaceGrotesk, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
                }
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(r.nombre, style = MaterialTheme.typography.titleMedium)
                    Text("${r.grupo} · ${r.equipo}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Column(horizontalAlignment = Alignment.End, verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text("${r.series} × ${r.reps}", fontFamily = SpaceGrotesk, fontWeight = FontWeight.SemiBold, fontSize = 15.sp)
                    Text(
                        r.pesoObjetivoKg?.let { "${formatKg(it)} kg" } ?: "Peso corporal",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@Composable
private fun NoPlanCard(state: TodayUi, onRetry: () -> Unit) {
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(MaterialTheme.colorScheme.surface).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        if (state.refreshFailed) {
            Text("No se pudo descargar tu plan", Modifier.semantics { heading() }, style = MaterialTheme.typography.titleLarge)
            Text(
                "Revisa tu conexión. Cuando lo descargues una vez, podrás entrenar sin señal.",
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        } else {
            Text("Todavía no tienes plan", Modifier.semantics { heading() }, style = MaterialTheme.typography.titleLarge)
            Text(
                "Tu entrenador te asignará uno desde el panel del gimnasio. Aparecerá aquí.",
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        OutlinedButton(
            onClick = onRetry,
            enabled = !state.refreshing,
            modifier = Modifier.heightIn(min = 48.dp),
            shape = RoundedCornerShape(12.dp),
        ) {
            Text("Volver a comprobar", color = MaterialTheme.colorScheme.onSurface)
        }
    }
}

