package com.gymvisual.app.ui.navigation

import kotlinx.serialization.Serializable

// Sin sesión
@Serializable object LoginRoute
@Serializable object RegisterRoute

// Con sesión
@Serializable object TodayRoute
@Serializable object RoutineRoute
@Serializable object ProgressRoute
