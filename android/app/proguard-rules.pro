# Reglas de R8 propias de GYMVISUAL.
#
# Retrofit 3, OkHttp 5, kotlinx-serialization, Room, Hilt/Dagger, WorkManager, Navigation y
# Coil 3 traen sus reglas dentro del AAR/JAR (consumer rules), así que aquí solo va lo
# específico de la app.

# Trazas de errores legibles (los nombres se pueden recuperar con mapping.txt).
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile

# Retrofit lee los tipos genéricos de los métodos de las interfaces de la API (suspend +
# Response<T>) por reflexión: conservar firmas y anotaciones.
-keepattributes Signature,InnerClasses,EnclosingMethod,RuntimeVisibleAnnotations,RuntimeVisibleParameterAnnotations,AnnotationDefault

# Modelos @Serializable (DTOs y rutas de Navigation): el serializador generado se busca por
# el Companion. kotlinx-serialization ya lo cubre; se deja explícito para el paquete propio.
-keepclassmembers @kotlinx.serialization.Serializable class com.gymvisual.app.** {
    static ** Companion;
    kotlinx.serialization.KSerializer serializer(...);
}
-keepclasseswithmembers class com.gymvisual.app.** {
    kotlinx.serialization.KSerializer serializer(...);
}
