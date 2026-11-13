"""PreToolUse: bloquea ediciones en carpetas generadas y archivos con secretos."""
import json
import sys
from pathlib import Path

sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
data = json.load(sys.stdin)
path = Path(data.get("tool_input", {}).get("file_path", ""))
parts = [p.lower() for p in path.parts]
joined = "/".join(parts)

blocked = (
    ".venv" in parts
    or "/android/build/" in joined
    or "/android/app/build/" in joined
    or "/android/.gradle/" in joined
)
if blocked:
    print(f"Bloqueado: {path} es una carpeta generada (venv/build/gradle).", file=sys.stderr)
    sys.exit(2)

name = path.name.lower()
secret = (name == ".env" or (name.startswith(".env.") and name != ".env.example")
          or name == "local.properties")
if secret:
    print(
        f"Bloqueado: {path} contiene secretos o rutas locales. "
        "Edítalo tú; usa .env.example para documentar variables.",
        file=sys.stderr,
    )
    sys.exit(2)
