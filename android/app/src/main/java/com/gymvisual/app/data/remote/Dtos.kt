package com.gymvisual.app.data.remote

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement

@Serializable
data class RegisterRequest(
    @SerialName("codigo_gimnasio") val codigoGimnasio: String,
    val nombre: String,
    val email: String,
    val password: String,
)

@Serializable
data class LoginRequest(val email: String, val password: String)

@Serializable
data class RefreshRequest(@SerialName("refresh_token") val refreshToken: String)

@Serializable
data class TokenPair(
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
)

/** Marca del gimnasio: nombre, logo y color principal. */
@Serializable
data class GymBranding(
    val nombre: String,
    @SerialName("logo_url") val logoUrl: String? = null,
    @SerialName("color_acento") val colorAcento: String,
)

@Serializable
data class Me(
    val id: String,
    val nombre: String,
    val email: String,
    val rol: String,
    val gym: GymBranding,
)

/** Cuerpo de error de la API: `detail` es un texto, o una lista en los errores de validación. */
@Serializable
data class ApiError(val detail: JsonElement? = null)
