package com.gymvisual.app.data

import android.util.Log
import com.gymvisual.app.data.local.SessionStore
import com.gymvisual.app.data.remote.ApiError
import com.gymvisual.app.data.remote.AuthApi
import com.gymvisual.app.data.remote.GymApi
import com.gymvisual.app.data.remote.GymBranding
import com.gymvisual.app.data.remote.LoginRequest
import com.gymvisual.app.data.remote.Me
import com.gymvisual.app.data.remote.RefreshRequest
import com.gymvisual.app.data.remote.RegisterRequest
import com.gymvisual.app.data.remote.TokenPair
import java.io.IOException
import java.util.concurrent.atomic.AtomicBoolean
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.flow.Flow
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonPrimitive
import retrofit2.HttpException

sealed interface AuthResult {
    data object Ok : AuthResult
    data class Error(val message: String) : AuthResult
}

sealed interface GymLookup {
    data class Found(val gym: GymBranding) : GymLookup
    data object NotFound : GymLookup
    data object Offline : GymLookup
}

@Singleton
class AuthRepository @Inject constructor(
    private val authApi: AuthApi,
    private val gymApi: GymApi,
    private val store: SessionStore,
    private val json: Json,
) {
    /** Perfil del socio con sesión iniciada, o null si no hay sesión. */
    val profile: Flow<Me?> = store.profile
    val lastGym: Flow<GymBranding?> = store.lastGym

    /** Marca guardada del gimnasio del socio; sirve sin conexión. */
    val branding: Flow<GymBranding?> = store.branding

    suspend fun login(email: String, password: String): AuthResult =
        startSession { authApi.login(LoginRequest(email.trim(), password)) }

    suspend fun register(code: String, name: String, email: String, password: String): AuthResult =
        startSession {
            authApi.register(RegisterRequest(code.trim(), name.trim(), email.trim(), password))
        }

    suspend fun findGym(code: String): GymLookup = try {
        GymLookup.Found(authApi.gymByCode(code.trim()))
    } catch (e: HttpException) {
        if (e.code() == 404) {
            GymLookup.NotFound
        } else {
            Log.w(TAG, "Respuesta inesperada al consultar el gimnasio: ${e.code()}")
            GymLookup.Offline
        }
    } catch (e: IOException) {
        Log.w(TAG, "No se pudo consultar el gimnasio", e)
        GymLookup.Offline
    }

    /** Vuelve a pedir el perfil: recoge cambios de marca y detecta sesiones caducadas. */
    suspend fun refreshProfile() {
        if (store.tokens() == null) return
        try {
            store.saveProfile(gymApi.me())
        } catch (_: IOException) {
            // Sin conexión: se sigue con el perfil guardado.
        } catch (_: HttpException) {
            // Si la sesión caducó, TokenAuthenticator ya la borró.
        }
    }

    private val brandingInFlight = AtomicBoolean(false)

    /**
     * Vuelve a pedir la marca del gimnasio. Si falla, se sigue con la guardada. Si ya hay
     * una petición en curso (al abrir la app la piden la sesión y Hoy), no se repite.
     */
    suspend fun refreshBranding() {
        if (store.tokens() == null || !brandingInFlight.compareAndSet(false, true)) return
        try {
            store.saveBranding(gymApi.branding())
        } catch (_: IOException) {
            // Sin conexión: se sigue con la marca guardada.
        } catch (e: HttpException) {
            // Si la sesión caducó, TokenAuthenticator ya la borró.
            Log.w(TAG, "No se pudo descargar la marca del gimnasio: ${e.code()}")
        } catch (e: SerializationException) {
            Log.w(TAG, "Marca del gimnasio con un formato inesperado", e)
        } finally {
            brandingInFlight.set(false)
        }
    }

    suspend fun logout() {
        val tokens = store.tokens()
        store.clear()
        if (tokens != null) {
            // Aviso al servidor; si no hay red, el token caduca solo.
            runCatching { authApi.logout(RefreshRequest(tokens.refreshToken)) }
        }
    }

    private suspend fun startSession(request: suspend () -> TokenPair): AuthResult = try {
        store.saveTokens(request())
        store.saveProfile(gymApi.me())
        refreshBranding()
        AuthResult.Ok
    } catch (e: HttpException) {
        store.clear()
        AuthResult.Error(messageFor(e))
    } catch (e: IOException) {
        Log.w(TAG, "No se pudo iniciar la sesión", e)
        store.clear()
        AuthResult.Error("No se pudo conectar con el servidor. Revisa tu conexión.")
    }

    private companion object {
        const val TAG = "GymVisual"
    }

    private fun messageFor(e: HttpException): String {
        val detail = runCatching {
            val body = e.response()?.errorBody()?.string().orEmpty()
            (json.decodeFromString<ApiError>(body).detail as? JsonPrimitive)?.content
        }.getOrNull()
        return when {
            detail != null -> detail
            e.code() == 422 -> "Revisa los datos: el correo o la contraseña no son válidos."
            else -> "Algo salió mal (${e.code()}). Inténtalo de nuevo."
        }
    }
}
