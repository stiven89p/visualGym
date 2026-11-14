package com.gymvisual.app.data

import android.content.Context
import android.util.Log
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.gymvisual.app.data.local.SessionStore
import com.gymvisual.app.data.remote.GymApi
import com.gymvisual.app.data.remote.ProgressDto
import dagger.hilt.android.qualifiers.ApplicationContext
import java.io.IOException
import java.time.LocalDate
import java.time.ZoneId
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.flow.first
import kotlinx.serialization.json.Json
import retrofit2.HttpException

private val Context.cacheDataStore by preferencesDataStore(name = "progress_cache")

/** Resultado de pedir el progreso: el último conocido y si está al día. */
data class ProgressResult(val progress: ProgressDto?, val fresh: Boolean)

/**
 * Progreso del socio (lo calcula el servidor con todo lo que ha enviado). Se guarda la última
 * respuesta para poder verla sin conexión.
 */
@Singleton
class ProgressRepository @Inject constructor(
    @ApplicationContext private val context: Context,
    private val api: GymApi,
    private val store: SessionStore,
    private val json: Json,
) {
    private val zone: String get() = ZoneId.systemDefault().id

    private suspend fun cacheKey() = store.profile.first()?.id?.let { stringPreferencesKey("progress_$it") }

    suspend fun progress(): ProgressResult {
        val key = cacheKey() ?: return ProgressResult(null, fresh = false)
        return try {
            val fresh = api.progress(zone)
            context.cacheDataStore.edit { it[key] = json.encodeToString(fresh) }
            ProgressResult(fresh, fresh = true)
        } catch (e: IOException) {
            Log.i(TAG, "Sin conexión: progreso guardado", e)
            ProgressResult(cached(key), fresh = false)
        } catch (e: HttpException) {
            Log.w(TAG, "No se pudo pedir el progreso: ${e.code()}")
            ProgressResult(cached(key), fresh = false)
        }
    }

    /** Días con sesión de esta semana según el servidor (incluye otros teléfonos), o null sin red. */
    suspend fun trainedDaysThisWeek(): Set<LocalDate>? = try {
        api.today(zone).semana.diasConSesion.map(LocalDate::parse).toSet()
    } catch (_: IOException) {
        null
    } catch (_: HttpException) {
        null
    }

    private suspend fun cached(key: androidx.datastore.preferences.core.Preferences.Key<String>): ProgressDto? =
        context.cacheDataStore.data.first()[key]?.let {
            runCatching { json.decodeFromString<ProgressDto>(it) }.getOrNull()
        }

    private companion object {
        const val TAG = "GymVisual"
    }
}
