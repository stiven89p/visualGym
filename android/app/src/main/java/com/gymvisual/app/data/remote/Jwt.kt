package com.gymvisual.app.data.remote

import java.util.Base64

private val SUBJECT = Regex("\"sub\"\\s*:\\s*\"([^\"]+)\"")

/**
 * Usuario (`sub`) al que pertenece un token de acceso. Solo lee el contenido, no comprueba la
 * firma: sirve para no reenviar una petición de un usuario con el token de otro.
 */
fun jwtSubject(token: String): String? {
    val payload = token.split('.').getOrNull(1) ?: return null
    val json = try {
        String(Base64.getUrlDecoder().decode(payload))
    } catch (_: IllegalArgumentException) {
        return null
    }
    return SUBJECT.find(json)?.groupValues?.get(1)
}
