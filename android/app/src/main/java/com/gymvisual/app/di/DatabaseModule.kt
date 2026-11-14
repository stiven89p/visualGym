package com.gymvisual.app.di

import android.content.Context
import androidx.room.Room
import com.gymvisual.app.data.local.db.GymVisualDatabase
import com.gymvisual.app.data.local.db.PlanDao
import com.gymvisual.app.data.local.db.WorkoutDao
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object DatabaseModule {

    @Provides
    @Singleton
    fun provideDatabase(@ApplicationContext context: Context): GymVisualDatabase =
        Room.databaseBuilder(context, GymVisualDatabase::class.java, "gymvisual.db").build()

    @Provides
    fun providePlanDao(db: GymVisualDatabase): PlanDao = db.planDao()

    @Provides
    fun provideWorkoutDao(db: GymVisualDatabase): WorkoutDao = db.workoutDao()
}
