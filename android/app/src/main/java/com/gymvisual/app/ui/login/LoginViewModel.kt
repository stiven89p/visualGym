package com.gymvisual.app.ui.login

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gymvisual.app.data.AuthRepository
import com.gymvisual.app.data.AuthResult
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class LoginUiState(
    val email: String = "",
    val password: String = "",
    val loading: Boolean = false,
    val error: String? = null,
)

@HiltViewModel
class LoginViewModel @Inject constructor(private val auth: AuthRepository) : ViewModel() {

    private val _state = MutableStateFlow(LoginUiState())
    val state: StateFlow<LoginUiState> = _state.asStateFlow()

    fun onEmailChange(value: String) = _state.update { it.copy(email = value, error = null) }
    fun onPasswordChange(value: String) = _state.update { it.copy(password = value, error = null) }

    /** Si el inicio de sesión funciona, la app cambia sola a la pantalla Hoy (ver GvNavHost). */
    fun submit() {
        val current = _state.value
        if (current.loading) return
        if (current.email.isBlank() || current.password.isEmpty()) {
            _state.update { it.copy(error = "Escribe tu correo y tu contraseña.") }
            return
        }
        _state.update { it.copy(loading = true, error = null) }
        viewModelScope.launch {
            val result = auth.login(current.email, current.password)
            _state.update {
                it.copy(loading = false, error = (result as? AuthResult.Error)?.message)
            }
        }
    }
}
