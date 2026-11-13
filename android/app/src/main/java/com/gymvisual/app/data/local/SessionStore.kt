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
 * Lo que la app recuerda de la sesión: los tokens (cifrados), el perfil del socio
 * y la marca del último gimnasio, para pintar el inicio de sesión con sus colores.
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

    suspend fun saveProfile(me: Me) {
        store.edit {
            it[PROFILE] = json.encodeToString(me)
            it[LAST_GYM] = json.encodeToString(me.gym)
        }
    }

    /** Cierra la sesión en el teléfono. La marca del último gimnasio se conserva. */
    suspend fun clear() {
        store.edit {
            it.remove(TOKENS)
            it.remove(PROFILE)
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
        val LAST_GYM = stringPreferencesKey("last_gym")
    }
}
