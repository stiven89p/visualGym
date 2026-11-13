package com.gymvisual.app.di

import com.gymvisual.app.BuildConfig
import com.gymvisual.app.data.remote.AuthApi
import com.gymvisual.app.data.remote.AuthInterceptor
import com.gymvisual.app.data.remote.GymApi
import com.gymvisual.app.data.remote.TokenAuthenticator
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import java.util.concurrent.TimeUnit
import javax.inject.Singleton
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

@Module
@InstallIn(SingletonComponent::class)
object NetworkModule {

    private val baseClient: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(20, TimeUnit.SECONDS)
            .build()
    }

    private fun retrofit(client: OkHttpClient, json: Json): Retrofit = Retrofit.Builder()
        .baseUrl(BuildConfig.API_BASE_URL)
        .client(client)
        .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
        .build()

    @Provides
    @Singleton
    fun provideJson(): Json = Json { ignoreUnknownKeys = true }

    @Provides
    @Singleton
    fun provideAuthApi(json: Json): AuthApi = retrofit(baseClient, json).create(AuthApi::class.java)

    @Provides
    @Singleton
    fun provideGymApi(
        json: Json,
        interceptor: AuthInterceptor,
        authenticator: TokenAuthenticator,
    ): GymApi {
        val client = baseClient.newBuilder()
            .addInterceptor(interceptor)
            .authenticator(authenticator)
            .build()
        return retrofit(client, json).create(GymApi::class.java)
    }
}
