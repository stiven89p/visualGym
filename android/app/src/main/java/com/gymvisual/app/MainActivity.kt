package com.gymvisual.app

import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gymvisual.app.ui.navigation.GvNavHost
import com.gymvisual.app.ui.session.SessionViewModel
import com.gymvisual.app.ui.theme.GymVisualTheme
import com.gymvisual.app.ui.theme.accentColorOf
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    private val sessionViewModel: SessionViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(Color.TRANSPARENT),
        )
        super.onCreate(savedInstanceState)
        setContent {
            val session by sessionViewModel.state.collectAsStateWithLifecycle()
            // La app toma el color del gimnasio del socio (o del último gimnasio usado).
            GymVisualTheme(accent = accentColorOf(session.gym)) {
                GvNavHost(session = session, onLogout = sessionViewModel::logout)
            }
        }
    }
}
