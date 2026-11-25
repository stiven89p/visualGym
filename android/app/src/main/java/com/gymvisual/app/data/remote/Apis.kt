package com.gymvisual.app.data.remote

import retrofit2.Call
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

/** Rutas que no llevan token de acceso. */
interface AuthApi {
    @POST("auth/register")
    suspend fun register(@Body body: RegisterRequest): TokenPair

    @POST("auth/login")
    suspend fun login(@Body body: LoginRequest): TokenPair

    /** Síncrona: la usa [TokenAuthenticator] desde el hilo de OkHttp. */
    @POST("auth/refresh")
    fun refresh(@Body body: RefreshRequest): Call<TokenPair>

    @POST("auth/logout")
    suspend fun logout(@Body body: RefreshRequest): Response<Unit>

    @GET("gyms/by-code/{codigo}")
    suspend fun gymByCode(@Path("codigo") codigo: String): GymBranding
}

/** Rutas con sesión iniciada: el cliente añade el token y lo refresca si caducó. */
interface GymApi {
    @GET("me")
    suspend fun me(): Me

    /** Nombre, logo y color del gimnasio del usuario. */
    @GET("gym/branding")
    suspend fun branding(): GymBranding

    @GET("me/plan")
    suspend fun myPlan(): MyPlanOut

    @POST("sync")
    suspend fun sync(@Body body: SyncRequest): SyncResponse

    @GET("me/progress")
    suspend fun progress(@Query("tz") tz: String): ProgressDto

    @GET("me/today")
    suspend fun today(@Query("tz") tz: String): TodayDto
}
