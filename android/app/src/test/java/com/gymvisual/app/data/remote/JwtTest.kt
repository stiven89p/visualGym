package com.gymvisual.app.data.remote

import java.util.Base64
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class JwtTest {

    private fun token(payload: String): String {
        val enc = Base64.getUrlEncoder().withoutPadding()
        return listOf("""{"alg":"HS256"}""", payload)
            .joinToString(".") { enc.encodeToString(it.toByteArray()) } + ".firma"
    }

    @Test
    fun readsTheUserIdFromTheToken() {
        val t = token("""{"sub":"6f1c2a9e-0000-4000-8000-000000000001","kind":"access"}""")
        assertEquals("6f1c2a9e-0000-4000-8000-000000000001", jwtSubject(t))
    }

    @Test
    fun anythingElseHasNoUser() {
        assertNull(jwtSubject("no-es-un-token"))
        assertNull(jwtSubject(token("""{"kind":"access"}""")))
        assertNull(jwtSubject("a.%%%.c"))
    }
}
