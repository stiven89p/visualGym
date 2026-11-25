package com.gymvisual.app.ui.navigation

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Home
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.gymvisual.app.data.remote.GymBranding
import com.gymvisual.app.data.remote.Me
import com.gymvisual.app.ui.login.LoginScreen
import com.gymvisual.app.ui.progress.ProgressScreen
import com.gymvisual.app.ui.register.RegisterScreen
import com.gymvisual.app.ui.routine.RoutineScreen
import com.gymvisual.app.ui.session.SessionState
import com.gymvisual.app.ui.today.TodayScreen

/**
 * La sesión decide qué grafo se muestra: al iniciar o cerrar sesión la app cambia
 * de uno a otro sola, sin que las pantallas tengan que navegar.
 */
@Composable
fun GvNavHost(session: SessionState, onLogout: () -> Unit) {
    when (session) {
        SessionState.Loading ->
            Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background))
        is SessionState.LoggedOut -> AuthNavHost(gym = session.lastGym)
        is SessionState.LoggedIn -> MainNavHost(me = session.me, gym = session.gym ?: session.me.gym, onLogout = onLogout)
    }
}

@Composable
private fun AuthNavHost(gym: GymBranding?) {
    val navController = rememberNavController()
    NavHost(
        navController = navController,
        startDestination = LoginRoute,
        modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background),
    ) {
        composable<LoginRoute> {
            LoginScreen(
                gym = gym,
                onCreateAccount = { navController.navigate(RegisterRoute) },
            )
        }
        composable<RegisterRoute> {
            RegisterScreen(onBackToLogin = { navController.popBackStack() })
        }
    }
}

private data class Tab(val route: Any, val label: String, val icon: ImageVector)

private val tabs = listOf(
    Tab(TodayRoute, "Hoy", Icons.Filled.Home),
    Tab(ProgressRoute, "Progreso", Icons.Filled.DateRange),
)

@Composable
private fun MainNavHost(me: Me, gym: GymBranding, onLogout: () -> Unit) {
    val navController = rememberNavController()
    val entry by navController.currentBackStackEntryAsState()
    val destination = entry?.destination
    val showBar = tabs.any { tab -> destination?.hasRoute(tab.route::class) == true }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        bottomBar = {
            if (showBar) {
                NavigationBar(containerColor = MaterialTheme.colorScheme.surface) {
                    tabs.forEach { tab ->
                        NavigationBarItem(
                            selected = destination?.hasRoute(tab.route::class) == true,
                            onClick = {
                                navController.navigate(tab.route) {
                                    popUpTo(navController.graph.findStartDestination().id) {
                                        saveState = true
                                    }
                                    launchSingleTop = true
                                    restoreState = true
                                }
                            },
                            icon = { Icon(tab.icon, contentDescription = null) },
                            label = { Text(tab.label) },
                            colors = NavigationBarItemDefaults.colors(
                                selectedIconColor = MaterialTheme.colorScheme.onPrimary,
                                indicatorColor = MaterialTheme.colorScheme.primary,
                            ),
                        )
                    }
                }
            }
        },
    ) { padding ->
        NavHost(
            navController = navController,
            startDestination = TodayRoute,
            modifier = Modifier.padding(padding),
        ) {
            composable<TodayRoute> {
                TodayScreen(
                    me = me,
                    gym = gym,
                    onStartRoutine = { navController.navigate(RoutineRoute) },
                    onLogout = onLogout,
                )
            }
            composable<RoutineRoute> {
                RoutineScreen(
                    onClose = { navController.popBackStack() },
                    onSeeProgress = {
                        navController.navigate(ProgressRoute) {
                            popUpTo(navController.graph.findStartDestination().id)
                            launchSingleTop = true
                        }
                    },
                )
            }
            composable<ProgressRoute> { ProgressScreen() }
        }
    }
}
