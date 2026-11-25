package com.gymvisual.app.data.local

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.gymvisual.app.data.remote.GymBranding
import com.gymvisual.app.data.remote.Me
import com.gymvisual.app.data.remote.TokenPair
import dagger.hilt.android.qualifiers.ApplicationContext
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json

private val Context.sessionDataStore by preferencesDataStore(name = "session")

/**
 * Lo que la app recuerda de la sesión: los tokens (cifrados), el perfil del socio,
 * la marca de su gimnasio (para pintarla sin conexión y al abrir la app sin parpadeo)
 * y la del último gimnasio, para pintar el inicio de sesión con sus colores.
 */
@Singleton
class SessionStore @Inject constructor(
    @ApplicationContext private val context: Context,
    private val json: Json,
    private val crypto: TokenCrypto,
) {
    private val store get() = context.sessionDataStore

    @Volatile private var cachedTokens: TokenPair? = null
    @Volatile private var tokensLoaded = false

    val profile: Flow<Me?> = store.data.map { prefs -> prefs[PROFILE]?.let { decode<Me>(it) } }

    /** Marca del gimnasio del socio con sesión iniciada (`GET /gym/branding`). */
    val branding: Flow<GymBranding?> =
        store.data.map { prefs -> prefs[BRANDING]?.let { decode<GymBranding>(it) } }

    val lastGym: Flow<GymBranding?> =
        store.data.map { prefs -> prefs[LAST_GYM]?.let { decode<GymBranding>(it) } }

    suspend fun tokens(): TokenPair? {
        if (!tokensLoaded) {
            cachedTokens = store.data.first()[TOKENS]
                ?.let(crypto::decrypt)
                ?.let { decode<TokenPair>(it) }
            tokensLoaded = true
        }
        return cachedTokens
    }

    suspend fun saveTokens(tokens: TokenPair) {
        store.edit { it[TOKENS] = crypto.encrypt(json.encodeToString(tokens)) }
        cachedTokens = tokens
        tokensLoaded = true
    }

    /** Si la sesión se cerró mientras llegaba la respuesta, no se guarda nada. */
    suspend fun saveProfile(me: Me) {
        store.edit {
            if (it[TOKENS] == null) return@edit
            it[PROFILE] = json.encodeToString(me)
            it[BRANDING] = json.encodeToString(me.gym)
            it[LAST_GYM] = json.encodeToString(me.gym)
        }
    }

    suspend fun saveBranding(branding: GymBranding) {
        store.edit {
            if (it[TOKENS] == null) return@edit
            it[BRANDING] = json.encodeToString(branding)
            it[LAST_GYM] = json.encodeToString(branding)
        }
    }

    /**
     * Cierra la sesión en el teléfono y borra la marca del gimnasio. La del último gimnasio
     * se conserva para que el inicio de sesión salga con sus colores.
     */
    suspend fun clear() {
        store.edit {
            it.remove(TOKENS)
            it.remove(PROFILE)
            it.remove(BRANDING)
        }
        cachedTokens = null
        tokensLoaded = true
    }

    // Versiones bloqueantes para OkHttp, que llama desde sus propios hilos (nunca el principal).
    fun tokensBlocking(): TokenPair? = runBlocking { tokens() }
    fun saveTokensBlocking(tokens: TokenPair) = runBlocking { saveTokens(tokens) }
    fun clearBlocking() = runBlocking { clear() }

    private inline fun <reified T> decode(text: String): T? =
        runCatching { json.decodeFromString<T>(text) }.getOrNull()

    private companion object {
        val TOKENS = stringPreferencesKey("tokens")
        val PROFILE = stringPreferencesKey("profile")
        val BRANDING = stringPreferencesKey("branding")
        val LAST_GYM = stringPreferencesKey("last_gym")
    }
}
