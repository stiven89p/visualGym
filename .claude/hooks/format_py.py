"""PostToolUse: formatea y pasa el linter (ruff) a los .py del backend recién editados.

Lo que ruff no puede corregir solo se devuelve a Claude (exit 2) para que lo arregle.
"""
import json
import subprocess
import sys
from pathlib import Path

sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
data = json.load(sys.stdin)
path = Path(data.get("tool_input", {}).get("file_path", ""))
root = Path(data.get("cwd", "."))
ruff = root / "backend" / ".venv" / "Scripts" / "ruff.exe"
backend = (root / "backend").resolve()

if path.suffix == ".py" and ruff.exists() and path.exists():
    resolved = path.resolve()
    if backend in resolved.parents and ".venv" not in resolved.parts:
        subprocess.run([str(ruff), "format", "--quiet", str(resolved)], cwd=backend, check=False)
        lint = subprocess.run(
            [str(ruff), "check", "--fix", "--quiet", "--output-format", "concise", str(resolved)],
            cwd=backend,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if lint.returncode != 0:
            salida = (lint.stdout + lint.stderr).strip()
            print(f"ruff check encontró problemas sin corrección automática:\n{salida}", file=sys.stderr)
            sys.exit(2)
        # Reformatea por si --fix movió imports o código.
        subprocess.run([str(ruff), "format", "--quiet", str(resolved)], cwd=backend, check=False)
