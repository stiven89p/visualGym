# GYMVISUAL — Diseño

Copia de las pantallas del canvas de diseño, tal como se publicaron el 13/11/2026.

- Canvas mejorado (fuente de verdad): https://claude.ai/artifact/8To16feKLYrjGbLn5rxGyi
- Canvas original: https://claude.ai/artifact/EN27PQa9kcoY6VuHCMX82B

Si se edita el canvas, esta copia no se actualiza sola.

## Sistema visual

| Token | Valor |
|---|---|
| Fondo | `#0C0E11` |
| Superficie | `#15181D` |
| Superficie elevada | `#1C2026` |
| Línea | `#262B33` |
| Texto | `#F3F5F7` |
| Texto secundario | `#A9B1BD` |
| Acento (por defecto) | `#C6F24E` lima · alternativas `#5CC8FF`, `#FFB347`, `#FF8A7A` |
| Texto sobre acento | `#0C0E11` |
| Aviso | `#FFC857` / `#FFB347` |

Tipografía: **Space Grotesk** (títulos y cifras) + **Inter** (texto). Objetivos táctiles de 44 px como mínimo.

## Pantallas

### App del socio (Android, 390 × 844)
| Archivo | Pantalla | Qué hace |
|---|---|---|
| `Login.dc.html` | Inicio de sesión | Correo, contraseña con mostrar/ocultar |
| `Main.dc.html` | Hoy | Rutina del día, semana, próximos ejercicios |
| `Rutina.dc.html` | Rutina en curso | − / + de peso y reps, cronómetro de descanso, 6 ejercicios, resumen final, modo sin conexión |
| `Progreso.dc.html` | Progreso | Sesiones, adherencia, gráfica por ejercicio, asistencia semanal |

### Panel del entrenador (web)
| Archivo | Pantalla | Qué hace |
|---|---|---|
| `Entrenador.dc.html` | Mis socios | Filtros, adherencia, plan del socio o estado vacío |
| `Planes.dc.html` | Planes de entrenamiento | Lista de planes, socios asignados, quitar ejercicios |
| `Ejercicios.dc.html` | Ejercicios | Biblioteca con filtro por grupo muscular y selección |

### Panel del administrador (web)
| Archivo | Pantalla | Qué hace |
|---|---|---|
| `Admin.dc.html` | Resumen | Indicadores, asistencia por día, avisos a socios inactivos |
| `Socios.dc.html` | Socios | Tabla con filtros por estado |
| `Marca.dc.html` | Marca de la app | Nombre, logo, color principal con vista previa |

`canvas.json` es el índice del canvas (posición y tamaño de cada pantalla).

Los archivos `.dc.html` usan el formato de componentes del editor de diseño de Claude: se ven en el canvas, no abriéndolos directamente en el navegador. Los datos (nombres, cifras, planes) son de ejemplo.
