"""Prueba funcional de GYMVISUAL desplegado: login del socio, marca, plan, sync idempotente y
lecturas repartidas entre nodos; el admin sube un logo desde el panel (va a S3).

Uso: python -I infra/prueba_funcional.py https://<distribucion>.cloudfront.net [logo.png]
Escribe infra/evidencias/13-prueba-funcional.txt.
"""

import datetime
import http.cookiejar
import json
import sys
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

BASE = sys.argv[1].rstrip("/")
API = BASE + "/api/v1"
SALIDA = Path(__file__).resolve().parent / "evidencias" / "13-prueba-funcional.txt"
lineas: list[str] = []


def log(texto: str) -> None:
    print(texto)
    lineas.append(texto)


def call(metodo: str, ruta: str, body: object = None, tok: str | None = None) -> tuple[int, dict]:
    h = {"content-type": "application/json"}
    if tok:
        h["authorization"] = "Bearer " + tok
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + ruta, data=data, headers=h, method=metodo)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, json.loads(r.read() or b"null")


def subir_logo(png: Path) -> None:
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    op.open(BASE + "/panel/login", timeout=20).read()
    csrf = next(c.value for c in jar if c.name == "gv_csrf")
    form = urllib.parse.urlencode(
        {"email": "admin.demo@example.com", "password": "demo1234", "csrf_token": csrf}
    ).encode()
    r = op.open(BASE + "/panel/login", data=form, timeout=20)
    log(f"POST /panel/login (admin) -> {r.status}, termina en {urllib.parse.urlparse(r.url).path}")
    csrf = next(c.value for c in jar if c.name == "gv_csrf")
    limite = uuid.uuid4().hex
    partes = []
    for nombre, valor in (("csrf_token", csrf), ("nombre", "Gimnasio Demo"), ("color_acento", "#C6F24E")):
        partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="{nombre}"\r\n\r\n{valor}\r\n'.encode())
    partes.append(
        f'--{limite}\r\nContent-Disposition: form-data; name="logo"; filename="logo.png"\r\n'
        "Content-Type: image/png\r\n\r\n".encode()
        + png.read_bytes()
        + f"\r\n--{limite}--\r\n".encode()
    )
    req = urllib.request.Request(
        BASE + "/panel/marca",
        data=b"".join(partes),
        headers={"content-type": f"multipart/form-data; boundary={limite}"},
        method="POST",
    )
    r = op.open(req, timeout=30)
    log(f"POST /panel/marca con logo PNG ({png.stat().st_size} bytes) -> {r.status}")


def main() -> None:
    log(f"# Prueba funcional contra {API} {datetime.datetime.now(datetime.UTC).isoformat()}")
    s, t = call("POST", "/auth/login", {"email": "socio.demo@example.com", "password": "demo1234"})
    tok = t["access_token"]
    log(f"POST /auth/login (socio) -> {s} (token JWT, expira en {t['expires_in']} s)")
    s, p = call("GET", "/me/plan", tok=tok)
    plan = p["plan"]
    log(f"GET /me/plan -> {s} plan: {plan['nombre']} ({len(plan['ejercicios'])} ejercicios)")
    ej = plan["ejercicios"][0]
    exid = ej.get("exercise_id") or ej.get("ejercicio", {}).get("id") or ej.get("id")
    sid = str(uuid.uuid4())
    ahora = datetime.datetime.now(datetime.UTC)
    lote = {
        "sesiones": [
            {
                "id": sid,
                "plan_id": plan["id"],
                "iniciada_en": ahora.isoformat(),
                "terminada_en": (ahora + datetime.timedelta(minutes=40)).isoformat(),
            }
        ],
        "series": [
            {
                "id": str(uuid.uuid4()),
                "session_id": sid,
                "exercise_id": exid,
                "n_serie": n,
                "peso_kg": "20.0",
                "reps": 12,
                "hecha_en": (ahora + datetime.timedelta(minutes=n)).isoformat(),
            }
            for n in (1, 2, 3)
        ],
    }
    for k in (1, 2):
        s, r = call("POST", "/sync", lote, tok)
        resumen = {"sesiones": len(r["sesiones"]), "series": len(r["series"]), "rechazadas": r["rechazadas"]}
        log(f"POST /sync (envío {k}, mismo lote) -> {s} {resumen}")
    for i in range(8):
        _, h = call("GET", "/health")
        _, td = call("GET", "/me/today?tz=America/Bogota", tok=tok)
        log(
            f"lectura {i + 1}: nodo {h['instancia']} ({h['zona']}) base={h['database']}"
            f" -> /me/today sesiones esta semana={td['semana']['hechas']}"
        )
    if len(sys.argv) > 2:
        subir_logo(Path(sys.argv[2]))
        _, b = call("GET", "/gym/branding", tok=tok)
        log(f"GET /gym/branding -> {b}")
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text("\n".join(lineas) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
