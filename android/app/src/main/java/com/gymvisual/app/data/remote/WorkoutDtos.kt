package com.gymvisual.app.data.remote

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// Los pesos llegan como texto ("40.00"): la API usa decimales exactos.

@Serializable
data class MyPlanOut(val plan: MyPlanDto? = null)

@Serializable
data class MyPlanDto(
    val id: String,
    val nombre: String,
    @SerialName("sesiones_por_semana") val sesionesPorSemana: Int,
    val ejercicios: List<MyPlanExerciseDto>,
)

@Serializable
data class MyPlanExerciseDto(
    val id: String,
    @SerialName("exercise_id") val exerciseId: String,
    val nombre: String,
    @SerialName("grupo_muscular") val grupoMuscular: String,
    val equipo: String,
    val orden: Int,
    val series: Int,
    val reps: String,
    @SerialName("peso_objetivo_kg") val pesoObjetivoKg: String? = null,
    val ultima: LastSetDto? = null,
)

@Serializable
data class LastSetDto(
    @SerialName("peso_kg") val pesoKg: String? = null,
    val reps: Int,
)

@Serializable
data class SyncRequest(
    val sesiones: List<SessionDto>,
    val series: List<SetDto>,
)

@Serializable
data class SessionDto(
    val id: String,
    @SerialName("plan_id") val planId: String?,
    @SerialName("iniciada_en") val iniciadaEn: String,
    @SerialName("terminada_en") val terminadaEn: String?,
)

@Serializable
data class SetDto(
    val id: String,
    @SerialName("session_id") val sessionId: String,
    @SerialName("exercise_id") val exerciseId: String,
    @SerialName("n_serie") val nSerie: Int,
    @SerialName("peso_kg") val pesoKg: String?,
    val reps: Int,
    @SerialName("hecha_en") val hechaEn: String,
)

@Serializable
data class SyncResponse(
    val sesiones: List<String>,
    val series: List<String>,
    val rechazadas: List<RejectedDto>,
)

@Serializable
data class RejectedDto(val id: String, val motivo: String)
