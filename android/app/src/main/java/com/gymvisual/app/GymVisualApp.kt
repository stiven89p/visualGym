package com.gymvisual.app

import android.app.Application
import androidx.hilt.work.HiltWorkerFactory
import androidx.work.Configuration
import coil3.ImageLoader
import coil3.PlatformContext
import coil3.SingletonImageLoader
import coil3.disk.DiskCache
import coil3.disk.directory
import coil3.network.okhttp.OkHttpNetworkFetcherFactory
import dagger.hilt.android.HiltAndroidApp
import javax.inject.Inject

@HiltAndroidApp
class GymVisualApp : Application(), Configuration.Provider, SingletonImageLoader.Factory {

    @Inject lateinit var workerFactory: HiltWorkerFactory

    /** WorkManager con la fábrica de Hilt, para que SyncWorker reciba sus dependencias. */
    override val workManagerConfiguration: Configuration
        get() = Configuration.Builder().setWorkerFactory(workerFactory).build()

    /**
     * Imágenes (el logo del gimnasio) con caché en disco: el logo sale sin conexión y al abrir
     * la app. Un logo nuevo siempre tiene otra dirección, así que la caché nunca queda vieja.
     */
    override fun newImageLoader(context: PlatformContext): ImageLoader =
        ImageLoader.Builder(context)
            .components { add(OkHttpNetworkFetcherFactory()) }
            .diskCache {
                DiskCache.Builder()
                    .directory(context.cacheDir.resolve("imagenes"))
                    .maxSizeBytes(20L * 1024 * 1024)
                    .build()
            }
            .build()
}
