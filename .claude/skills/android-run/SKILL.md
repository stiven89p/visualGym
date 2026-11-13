---
name: android-run
description: Compila la app Android, la instala en el emulador o dispositivo conectado, redirige el puerto 8000 hacia la API local y la abre. Úsalo para ejecutar o probar la app Android, o cuando la app no llega a la API tras reiniciar el emulador.
---

# android-run

`adb` está en `$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe` (PowerShell). El paquete de la app es `com.gymvisual.app`.

## Pasos

1. Comprueba que hay un dispositivo:
   ```
   & "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" devices
   ```
   Si la lista está vacía, pide al usuario que arranque el emulador y no sigas.
2. Comprueba que la API responde (`docker compose ps`); si no está levantada, `docker compose up -d`.
3. Compila e instala (desde `android/`; puede tardar varios minutos, ejecútalo en segundo plano si hace falta):
   ```
   .\gradlew.bat installDebug
   ```
4. Redirige el puerto para que la app llegue a la API. Hay que repetirlo cada vez que se reinicia el emulador:
   ```
   & "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" reverse tcp:8000 tcp:8000
   ```
5. Abre la app:
   ```
   & "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" shell monkey -p com.gymvisual.app -c android.intent.category.LAUNCHER 1
   ```
6. Si algo falla al arrancar, mira el log:
   ```
   & "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" logcat -d -t 200 --pid=$(& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" shell pidof com.gymvisual.app)
   ```

## Diagnóstico rápido

- **La app no conecta con la API**: casi siempre falta el `adb reverse` (paso 4) o la API no está levantada.
- **Fallo de compilación**: muestra el primer error de Kotlin/KSP con archivo y línea; no edites nada en `android/build`, `android/app/build` ni `android/.gradle`.
- Datos de ejemplo: `docker compose exec api python -m app.seed` (contraseña `demo1234`, códigos `DEMO01` y `TITAN2`).
