"""PreToolUse: impide editar migraciones de Alembic que ya están confirmadas en git.

Las migraciones nuevas (aún sin commit) se pueden editar con normalidad.
"""
import json
import subprocess
import sys
from pathlib import Path

sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
data = json.load(sys.stdin)
raw = data.get("tool_input", {}).get("file_path", "")
if not raw:
    sys.exit(0)

root = Path(data.get("cwd", ".")).resolve()
path = Path(raw)
if not path.is_absolute():
    path = root / path
path = path.resolve()

versions = (root / "backend" / "alembic" / "versions").resolve()
if versions not in path.parents or path.suffix != ".py":
    sys.exit(0)

rel = path.relative_to(root).as_posix()
en_head = subprocess.run(
    ["git", "cat-file", "-e", f"HEAD:{rel}"],
    cwd=root,
    check=False,
    capture_output=True,
)
if en_head.returncode == 0:
    print(
        f"Bloqueado: {rel} es una migración ya confirmada en git. "
        "No se reescribe el historial de Alembic: crea una migración nueva "
        "(skill /new-migration) que corrija lo necesario.",
        file=sys.stderr,
    )
    sys.exit(2)
