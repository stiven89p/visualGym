"""Convierte las evidencias de texto (infra/evidencias/*.txt) en imágenes tipo terminal
para el documento (docs/entregable-final/evidencias/evid_XX_*.png).

Uso: python -I infra/render_evidencias.py
Una captura de consola puesta a mano con el mismo nombre no se sobrescribe (usa --forzar).
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
ORIGEN = RAIZ / "infra" / "evidencias"
DESTINO = RAIZ / "docs" / "entregable-final" / "evidencias"

# archivo de salida -> (título, [archivos de texto], máximo de líneas de cada uno)
MAPA = {
    "evid_01_terraform_apply": ("terraform apply: salidas", ["01-terraform-output.txt"], 40),
    "evid_02_vpc_subredes": ("VPC 10.0.0.0/16: subredes en dos zonas", ["04-subredes.txt"], 40),
    "evid_03_ec2_dos_zonas": ("EC2: nodos de la API en us-east-1a y us-east-1b", ["05-instancias.txt"], 40),
    "evid_04_target_group": ("ALB: target group con los dos nodos sanos", ["07-target-health.txt"], 40),
    "evid_05_rds": ("RDS PostgreSQL en la subred privada de datos", ["06-rds.txt"], 40),
    "evid_06_security_groups": (
        "Security groups y reglas",
        ["02-security-groups.txt", "03-security-groups-detalle.txt"],
        30,
    ),
    "evid_07_curl_zonas": ("20 peticiones por CloudFront: el ALB reparte entre zonas", ["08-health-20-peticiones.txt"], 30),
    "evid_08_api_rds_entre_zonas": (
        "Nodos por SSM: API (zona b) -> RDS (zona a) y logos en S3; prueba funcional",
        ["14-nodos-por-ssm.txt", "13-prueba-funcional.txt"],
        20,
    ),
    "evid_09_cloudwatch_logs": ("CloudWatch Logs: /gymvisual/api", ["09-cloudwatch-logs.txt"], 28),
    "evid_10_alarmas": ("CloudWatch: alarmas", ["10-alarmas.txt"], 40),
    "evid_12_costo": ("Costo de la prueba", ["15-costo.txt"], 40),
    "evid_13_destroy": ("terraform destroy", ["16-destroy.txt"], 40),
}

FONDO, TEXTO, TENUE, ACENTO = "#0C0E11", "#E6E9EE", "#8A93A0", "#C6F24E"
MAX_ANCHO = 150


def fuente(tamano: int) -> ImageFont.FreeTypeFont:
    for nombre in ("consola.ttf", "cour.ttf"):
        try:
            return ImageFont.truetype(f"C:/Windows/Fonts/{nombre}", tamano)
        except OSError:
            continue
    return ImageFont.load_default()  # type: ignore[return-value]


def lineas_de(archivo: Path, maximo: int) -> list[str]:
    texto = archivo.read_text(encoding="utf-8", errors="replace").splitlines()
    texto = [ln[:MAX_ANCHO] for ln in texto]
    if len(texto) > maximo:
        texto = texto[:maximo] + [f"... ({len(texto) - maximo} líneas más en infra/evidencias/{archivo.name})"]
    return texto


def render(salida: Path, titulo: str, bloques: list[tuple[str, list[str]]]) -> None:
    f, ft = fuente(18), fuente(22)
    alto_linea = 24
    filas = sum(len(b) + 2 for _, b in bloques)
    ancho_txt = max([len(ln) for _, b in bloques for ln in b] + [len(titulo)])
    ancho = int(min(ancho_txt, MAX_ANCHO) * 10.2) + 60
    alto = 70 + filas * alto_linea + 20
    im = Image.new("RGB", (ancho, alto), FONDO)
    d = ImageDraw.Draw(im)
    for i, color in enumerate(("#FF5F57", "#FEBC2E", "#28C840")):
        d.ellipse((20 + i * 24, 18, 34 + i * 24, 32), fill=color)
    d.text((100, 14), titulo, font=ft, fill=ACENTO)
    y = 60
    for nombre, lineas in bloques:
        d.text((30, y), f"infra/evidencias/{nombre}", font=f, fill=TENUE)
        y += alto_linea
        for ln in lineas:
            color = TENUE if ln.startswith("#") else (ACENTO if ln.startswith("$") else TEXTO)
            d.text((30, y), ln, font=f, fill=color)
            y += alto_linea
        y += alto_linea
    im.save(salida)


def main() -> None:
    forzar = "--forzar" in sys.argv
    DESTINO.mkdir(parents=True, exist_ok=True)
    for nombre, (titulo, archivos, maximo) in MAPA.items():
        salida = DESTINO / f"{nombre}.png"
        if salida.exists() and not forzar and salida.stat().st_size > 0 and nombre != "evid_13_destroy":
            marca = salida.with_suffix(".auto")
            if not marca.exists():
                print(f"  {salida.name}: ya existe (captura propia), no se toca")
                continue
        existentes = [ORIGEN / a for a in archivos if (ORIGEN / a).exists()]
        if not existentes:
            print(f"  {nombre}: falta {archivos}")
            continue
        render(salida, titulo, [(a.name, lineas_de(a, maximo)) for a in existentes])
        salida.with_suffix(".auto").write_text("generada desde texto\n", encoding="utf-8")
        print(f"  {salida.name}")


if __name__ == "__main__":
    main()
