package com.gymvisual.app.data.remote

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class ProgressDto(
    @SerialName("sesiones_mes") val sesionesMes: Int,
    @SerialName("objetivo_mes") val objetivoMes: Int,
    val adherencia: Int? = null,
    @SerialName("objetivo_semana") val objetivoSemana: Int,
    val semanas: List<WeekCountDto>,
    val ejercicios: List<ExerciseProgressDto>,
)

@Serializable
data class WeekCountDto(val inicio: String, val sesiones: Int)

@Serializable
data class ExerciseProgressDto(
    @SerialName("exercise_id") val exerciseId: String,
    val nombre: String,
    val semanas: List<WeekBestDto>,
    @SerialName("mejor_kg") val mejorKg: String? = null,
    @SerialName("ganancia_kg") val gananciaKg: String? = null,
)

@Serializable
data class WeekBestDto(val inicio: String, @SerialName("mejor_kg") val mejorKg: String? = null)

@Serializable
data class TodayDto(val semana: WeekDto)

@Serializable
data class WeekDto(
    val inicio: String,
    @SerialName("dias_con_sesion") val diasConSesion: List<String>,
)
