package com.gymvisual.app.data.remote

import com.gymvisual.app.data.local.SessionStore
import java.io.IOException
import javax.inject.Inject
import javax.inject.Singleton
import okhttp3.Authenticator
import okhttp3.Interceptor
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route

private const val HEADER = "Authorization"
private const val PREFIX = "Bearer "

/** Añade el token de acceso a cada petición. */
@Singleton
class AuthInterceptor @Inject constructor(private val store: SessionStore) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val token = store.tokensBlocking()?.accessToken
        val request = if (token == null) {
            chain.request()
        } else {
            chain.request().newBuilder().header(HEADER, PREFIX + token).build()
        }
        return chain.proceed(request)
    }
}

/**
 * Cuando la API responde 401, cambia el token de refresco por un par nuevo y repite la petición.
 * Si el refresco también es rechazado, se borra la sesión y la app vuelve al inicio de sesión.
 */
@Singleton
class TokenAuthenticator @Inject constructor(
    private val store: SessionStore,
    private val authApi: AuthApi,
) : Authenticator {

    override fun authenticate(route: Route?, response: Response): Request? {
        if (response.priorResponse != null) return null // ya se reintentó una vez

        synchronized(this) {
            val current = store.tokensBlocking() ?: return null
            val sent = response.request.header(HEADER)?.removePrefix(PREFIX)

            // Si ahora hay otro usuario con la sesión iniciada, esta petición no se repite:
            // sus datos irían a la cuenta equivocada.
            if (sent != null && jwtSubject(sent) != jwtSubject(current.accessToken)) return null

            // Otra petición pudo refrescar mientras esta esperaba: se usa el token nuevo.
            val access = if (sent != null && sent != current.accessToken) {
                current.accessToken
            } else {
                val result = try {
                    authApi.refresh(RefreshRequest(current.refreshToken)).execute()
                } catch (_: IOException) {
                    return null
                }
                val pair = result.body()
                if (!result.isSuccessful || pair == null) {
                    if (result.code() == 401) store.clearBlocking()
                    return null
                }
                store.saveTokensBlocking(pair)
                pair.accessToken
            }
            return response.request.newBuilder().header(HEADER, PREFIX + access).build()
        }
    }
}
