package com.gymvisual.app.ui.components

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.unit.dp

/** Iconos de trazo (24×24) con los mismos paths que el diseño. */
object GvIcons {
    private fun stroke(name: String, path: String, width: Float = 2f): ImageVector =
        ImageVector.Builder(name, 24.dp, 24.dp, 24f, 24f).addPath(
            pathData = addPathNodes(path),
            stroke = SolidColor(Color.Black),
            strokeLineWidth = width,
            strokeLineCap = StrokeCap.Round,
            strokeLineJoin = StrokeJoin.Round,
        ).build()

    val Minus = stroke("Minus", "M5 12h14", 2.4f)
    val Plus = stroke("Plus", "M12 5v14M5 12h14", 2.4f)
    val Check = stroke("Check", "M20 6 9 17l-5-5", 2.4f)
    val Back = stroke("Back", "M15 18l-6-6 6-6")
    val Logout = stroke("Logout", "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9")
    val CloudOff = stroke(
        "CloudOff",
        "M2 2l20 20M5.8 5.8A6 6 0 0 0 7 17h10M20.4 15.6A4 4 0 0 0 17 9h-1.3A6 6 0 0 0 10 5.2",
    )
    val Sync = stroke("Sync", "M21 12a9 9 0 0 1-15.5 6.3L3 16M3 12a9 9 0 0 1 15.5-6.3L21 8M21 3v5h-5M3 21v-5h5")
}
