package com.gymvisual.app.data.sync

import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.gymvisual.app.data.SyncResult
import com.gymvisual.app.data.TrainingRepository
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject

/** Envía al servidor las sesiones y series pendientes. Si falla la red, WorkManager reintenta. */
@HiltWorker
class SyncWorker @AssistedInject constructor(
    @Assisted context: Context,
    @Assisted params: WorkerParameters,
    private val training: TrainingRepository,
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result = when (training.syncPending()) {
        SyncResult.DONE -> Result.success()
        SyncResult.RETRY -> Result.retry()
        // Sin sesión no se puede enviar; se enviará cuando vuelva a entrar.
        SyncResult.LOGGED_OUT -> Result.success()
    }
}
