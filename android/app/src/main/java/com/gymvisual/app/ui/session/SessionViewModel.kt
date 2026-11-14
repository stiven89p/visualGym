package com.gymvisual.app.ui.session

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gymvisual.app.data.AuthRepository
import com.gymvisual.app.data.TrainingRepository
import com.gymvisual.app.data.remote.GymBranding
import com.gymvisual.app.data.remote.Me
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

sealed interface SessionState {
    data object Loading : SessionState
    data class LoggedOut(val lastGym: GymBranding?) : SessionState
    data class LoggedIn(val me: Me) : SessionState

    /** Marca a aplicar: la del gimnasio del socio, o la del último gimnasio usado. */
    val gym: GymBranding?
        get() = when (this) {
            is LoggedIn -> me.gym
            is LoggedOut -> lastGym
            Loading -> null
        }
}

@HiltViewModel
class SessionViewModel @Inject constructor(
    private val auth: AuthRepository,
    private val training: TrainingRepository,
) : ViewModel() {

    val state: StateFlow<SessionState> =
        combine(auth.profile, auth.lastGym) { me, lastGym ->
            if (me != null) SessionState.LoggedIn(me) else SessionState.LoggedOut(lastGym)
        }.stateIn(viewModelScope, SharingStarted.Eagerly, SessionState.Loading)

    init {
        viewModelScope.launch { auth.refreshProfile() }
    }

    fun logout() {
        viewModelScope.launch {
            // Lo entrenado que falte por enviar se queda en el teléfono y se envía al volver a entrar.
            training.signOut { auth.logout() }
        }
    }
}
