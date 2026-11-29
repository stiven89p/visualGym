"""Genera los diagramas del entregable final (SVG) con una sola notación y leyenda.

Uso (desde la raíz del repo):
    python docs/entregable-final/diagramas/gen_diagramas.py
Después, render_png.ps1 convierte cada SVG en PNG con Edge sin interfaz.
"""

from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent

# Paleta sobria: un color por tipo de recurso.
KINDS = {
    "cliente": ("#EEF1F5", "#4A5A70"),  # usuarios y dispositivos
    "borde": ("#E4F2EE", "#2E7A68"),  # DNS, CDN, WAF, balanceador, NAT, gateways
    "computo": ("#FCEFDF", "#B0651B"),  # EC2, contenedores, registro de imágenes
    "datos": ("#E3EBF8", "#2C579E"),  # bases de datos, almacenamiento, copias
    "gestion": ("#EFEAF6", "#674A90"),  # seguridad, identidad, monitoreo, costos
    "local": ("#F2F2F2", "#6B6B6B"),  # equipos on-premise
}
SPOF = "#B8322A"
TEXT = "#1E2430"
MUTED = "#5A6372"
LINE = "#3A4250"

FONT = "Arial, Helvetica, sans-serif"


class Svg:
    def __init__(self, w: int, h: int, title: str, subtitle: str = "") -> None:
        self.w, self.h = w, h
        self.parts: list[str] = []
        self.text(24, 34, title, 22, bold=True)
        if subtitle:
            self.text(24, 58, subtitle, 15, color=MUTED)

    # --- primitivas ---
    def text(self, x, y, s, size=13, bold=False, color=TEXT, anchor="start", italic=False):
        weight = "bold" if bold else "normal"
        style = "italic" if italic else "normal"
        self.parts.append(
            f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" '
            f'font-weight="{weight}" font-style="{style}" fill="{color}" '
            f'text-anchor="{anchor}">{escape(s)}</text>'
        )

    def box(self, x, y, w, h, kind, title, lines=(), spof=False, center=False):
        fill, stroke = KINDS[kind]
        sw = 1.6
        if spof:
            stroke, sw = SPOF, 2.8
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}"/>'
        )
        # franja lateral del tipo de recurso
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="6" height="{h}" rx="3" fill="{KINDS[kind][1]}"/>'
        )
        tx = x + w / 2 if center else x + 16
        anchor = "middle" if center else "start"
        n = 1 + len(lines)
        top = y + h / 2 - (n - 1) * 9.5 + 6
        self.text(tx, top, title, 16.5, bold=True, anchor=anchor)
        for i, ln in enumerate(lines):
            self.text(tx, top + 19 * (i + 1), ln, 14, color=MUTED, anchor=anchor)

    def frame(self, x, y, w, h, label, kind="region", fill="none"):
        styles = {
            "region": ("#7A8494", "none", 1.4),
            "vpc": ("#2E7A68", "8 5", 1.6),
            "az": ("#8A93A3", "4 4", 1.2),
            "subnet_pub": ("#9CCBBE", "none", 1.0),
            "subnet_priv": ("#B9C3D3", "none", 1.0),
            "local": ("#9A9A9A", "none", 1.4),
        }
        stroke, dash, sw = styles[kind]
        if kind == "subnet_pub" and fill == "none":
            fill = "#F3FAF7"
        if kind == "subnet_priv" and fill == "none":
            fill = "#F6F8FB"
        if kind == "local" and fill == "none":
            fill = "#FAFAFA"
        d = "" if dash == "none" else f' stroke-dasharray="{dash}"'
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}"{d}/>'
        )
        if label:
            self.text(x + 12, y + 21, label, 15, bold=kind in ("region", "vpc", "local"), color=MUTED)

    def arrow(self, pts, style="traffic", label=None, lpos=None, both=False, color=LINE, lanchor="start"):
        dash = {"traffic": "", "replica": ' stroke-dasharray="7 5"', "mgmt": ' stroke-dasharray="2 4"'}[style]
        marker = {"traffic": "a-t", "replica": "a-r", "mgmt": "a-m"}[style]
        p = " ".join(f"{x},{y}" for x, y in pts)
        start = f' marker-start="url(#{marker}s)"' if both else ""
        self.parts.append(
            f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="1.8"{dash} '
            f'marker-end="url(#{marker})"{start}/>'
        )
        if label:
            lx, ly = lpos if lpos else ((pts[0][0] + pts[-1][0]) / 2 + 6, (pts[0][1] + pts[-1][1]) / 2)
            self.label(lx, ly, label, lanchor)

    def label(self, x, y, s, anchor="start"):
        wpx = len(s) * 7.6 + 8
        rx = x - 4 if anchor == "start" else (x - wpx / 2 if anchor == "middle" else x - wpx + 4)
        self.parts.append(
            f'<rect x="{rx}" y="{y - 14}" width="{wpx}" height="19" rx="3" fill="#FFFFFF" fill-opacity="0.92"/>'
        )
        self.text(x, y, s, 13.5, color="#2A3140", anchor=anchor)

    def legend(self, y, spof=False):
        x = 24
        self.parts.append(f'<line x1="24" y1="{y - 14}" x2="{self.w - 24}" y2="{y - 14}" stroke="#D5D9E0"/>')
        self.text(x, y + 6, "Leyenda:", 14, bold=True)
        x += 80
        items = [
            ("cliente", "Cliente / usuario"),
            ("borde", "Borde y red"),
            ("computo", "Cómputo"),
            ("datos", "Datos"),
            ("gestion", "Seguridad y gestión"),
        ]
        if spof:
            items = [("local", "Equipo on-premise")] + items
        for kind, name in items:
            f, s = KINDS[kind]
            self.parts.append(
                f'<rect x="{x}" y="{y - 6}" width="22" height="16" rx="3" fill="{f}" stroke="{s}" stroke-width="1.4"/>'
            )
            self.text(x + 28, y + 6, name, 14)
            x += 40 + len(name) * 8.2
        if spof:
            self.parts.append(
                f'<rect x="{x}" y="{y - 6}" width="34" height="16" rx="3" fill="#fff" stroke="{SPOF}" stroke-width="2.8"/>'
            )
            self.text(x + 40, y + 6, "Punto único de falla", 14)
        y2 = y + 28
        x = 104
        for style, name in (
            ("traffic", "Tráfico (petición)"),
            ("replica", "Réplica / copia de respaldo"),
            ("mgmt", "Gestión / aprovisionamiento"),
        ):
            self.arrow([(x, y2), (x + 40, y2)], style)
            self.text(x + 48, y2 + 5, name, 14)
            x += 70 + len(name) * 7.8
        self.parts.append(
            f'<rect x="{x}" y="{y2 - 8}" width="34" height="16" rx="3" fill="none" stroke="#2E7A68" '
            f'stroke-width="1.6" stroke-dasharray="8 5"/>'
        )
        self.text(x + 40, y2 + 5, "VPC", 14)
        x += 80
        self.parts.append(
            f'<rect x="{x}" y="{y2 - 8}" width="34" height="16" rx="3" fill="none" stroke="#8A93A3" '
            f'stroke-width="1.2" stroke-dasharray="4 4"/>'
        )
        self.text(x + 40, y2 + 5, "Zona de disponibilidad", 14)

    def save(self, name: str) -> None:
        defs = []
        for key, dash in (("a-t", ""), ("a-r", ""), ("a-m", "")):
            defs.append(
                f'<marker id="{key}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker>'
            )
            defs.append(
                f'<marker id="{key}s" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker>'
            )
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}">'
            f'<defs>{"".join(defs)}</defs>'
            f'<rect width="100%" height="100%" fill="#FFFFFF"/>' + "".join(self.parts) + "</svg>"
        )
        (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")
        print("escrito", name, self.w, self.h)


# ---------------------------------------------------------------- (a) AS-IS
def as_is() -> None:
    s = Svg(1300, 480, "AS-IS: piloto on-premise en la oficina del equipo",
            "Todo el servicio depende de un solo PC; el respaldo está en el mismo sitio")
    s.box(30, 130, 230, 70, "cliente", "Celulares de socios", ["App Android · Room offline"])
    s.box(300, 130, 190, 70, "cliente", "Red del gimnasio", ["Wi-Fi o datos 4G"])
    s.box(530, 130, 150, 70, "borde", "Internet", ["ISP"], center=True)
    s.frame(720, 80, 450, 300, "Oficina (on-premise)", "local")
    s.box(745, 115, 400, 60, "borde", "Router + firewall básico", ["IP pública fija · solo 443 redirigido"], spof=True)
    s.box(745, 205, 400, 70, "local", "PC servidor único", ["API REST + PostgreSQL · Ubuntu · i5, 16 GB"], spof=True)
    s.box(745, 300, 180, 60, "local", "UPS 1 kVA", ["~15 min de energía"])
    s.box(965, 300, 180, 60, "datos", "Disco USB 2 TB", ["copia semanal manual"], spof=True)
    s.arrow([(260, 165), (300, 165)], label=None)
    s.arrow([(490, 165), (530, 165)])
    s.arrow([(680, 165), (745, 145)], label="HTTPS 443", lpos=(668, 128))
    s.arrow([(945, 175), (945, 205)])
    s.arrow([(1055, 275), (1055, 300)], "replica")
    s.arrow([(835, 300), (835, 275)], "mgmt")
    s.legend(428, spof=True)
    s.save("a_as_is")


# ---------------------------------------------------------------- (b) TO-BE
def to_be() -> None:
    s = Svg(1300, 1030, "TO-BE en producción: AWS us-east-1, dos zonas de disponibilidad",
            "Año 1 (6.000 socios): API en EC2 con Auto Scaling, RDS Multi-AZ y datos en subredes privadas")
    s.box(150, 75, 270, 60, "cliente", "App Android de marca", ["Room: funciona sin conexión"])
    s.box(460, 75, 270, 60, "cliente", "Panel web (navegador)", ["entrenadores y administradores"])
    s.box(150, 170, 580, 60, "borde", "Route 53  →  CloudFront + AWS WAF", ["DNS, TLS 1.2+, reglas gestionadas y límite por IP"])
    s.arrow([(285, 135), (285, 170)], label="HTTPS 443", lpos=(292, 157))
    s.arrow([(595, 135), (595, 170)], label="HTTPS 443", lpos=(602, 157))

    s.frame(30, 255, 1240, 615, "Región AWS us-east-1", "region")
    s.frame(50, 290, 880, 560, "VPC 10.0.0.0/16", "vpc")
    s.frame(70, 320, 410, 515, "Zona us-east-1a", "az")
    s.frame(500, 320, 410, 515, "Zona us-east-1b", "az")
    # subredes
    for x, c1, c2, c3 in ((85, "10.0.1.0/24", "10.0.11.0/24", "10.0.21.0/24"),
                          (515, "10.0.2.0/24", "10.0.12.0/24", "10.0.22.0/24")):
        s.frame(x, 345, 380, 140, f"Pública {c1}", "subnet_pub")
        s.frame(x, 505, 380, 140, f"Privada de aplicación {c2}", "subnet_priv")
        s.frame(x, 665, 380, 150, f"Privada de datos {c3}", "subnet_priv")
    s.box(100, 375, 795, 50, "borde", "Application Load Balancer (nodos en ambas zonas) · sg-alb",
          ["health check /api/v1/health cada 10 s"], center=True)
    s.box(100, 433, 170, 42, "borde", "NAT Gateway", [])
    s.box(530, 433, 200, 42, "borde", "Endpoint S3 (gateway)", [])
    s.box(100, 540, 350, 85, "computo", "EC2 t3.small · API FastAPI", ["Auto Scaling Group (mín. 2, máx. 6)", "contenedor Docker · sg-api"])
    s.box(530, 540, 350, 85, "computo", "EC2 t3.small · API FastAPI", ["Auto Scaling Group (mín. 2, máx. 6)", "contenedor Docker · sg-api"])
    s.box(100, 705, 350, 75, "datos", "RDS PostgreSQL 16 primaria", ["db.t3.small · cifrada con KMS · sg-rds"])
    s.box(530, 705, 350, 75, "datos", "RDS standby (Multi-AZ)", ["asume en 1–2 min, mismo endpoint"])
    s.arrow([(380, 425), (380, 540)], label="HTTP 8000", lpos=(388, 498))
    s.arrow([(810, 425), (810, 540)], label="HTTP 8000", lpos=(818, 498))
    s.arrow([(440, 230), (440, 375)], label="HTTPS + cabecera secreta", lpos=(448, 300))
    s.arrow([(380, 625), (380, 705)], label="5432 TLS", lpos=(310, 685))
    s.arrow([(600, 625), (600, 655), (420, 655), (420, 705)], label="5432 TLS (entre zonas)", lpos=(450, 650))
    s.arrow([(450, 742), (530, 742)], "replica", both=True)
    s.label(490, 800, "réplica síncrona", "middle")
    # servicios regionales
    s.box(960, 300, 290, 62, "datos", "Amazon S3", ["logos, fotos y backups · versionado"])
    s.box(960, 382, 290, 62, "computo", "Amazon ECR", ["imagen Docker de la API"])
    s.box(960, 464, 290, 62, "gestion", "Secrets Manager + KMS", ["contraseña de RDS y clave JWT"])
    s.box(960, 546, 290, 62, "gestion", "CloudWatch + SNS", ["logs, métricas, alarmas, dashboard"])
    s.box(960, 628, 290, 62, "gestion", "IAM + CloudTrail", ["rol de instancia, auditoría"])
    s.box(960, 710, 290, 62, "gestion", "Systems Manager", ["Session Manager, sin SSH"])
    s.arrow([(880, 570), (920, 570), (920, 331), (960, 331)])
    s.arrow([(880, 600), (960, 577)])
    s.box(100, 895, 350, 55, "datos", "Snapshots en us-east-2 (DR)", ["copia diaria en otra región"])
    s.arrow([(200, 780), (200, 895)], "replica", label="snapshot diario", lpos=(208, 880))
    s.legend(975)
    s.save("b_to_be")


# ---------------------------------------------------------------- (c) Red
def red() -> None:
    s = Svg(1300, 980, "Topología de red: subredes, rutas y grupos de seguridad",
            "Cada capa solo acepta tráfico del grupo de seguridad de la capa anterior")
    s.box(50, 75, 830, 55, "borde", "Internet → CloudFront",
          ["solo las IP de la lista de prefijos com.amazonaws.global.cloudfront.origin-facing"], center=True)
    s.box(340, 160, 250, 44, "borde", "Internet Gateway", [], center=True)
    s.arrow([(465, 130), (465, 160)])
    s.frame(30, 225, 870, 625, "VPC 10.0.0.0/16 (us-east-1)", "vpc")
    s.frame(45, 255, 415, 580, "Zona us-east-1a", "az")
    s.frame(470, 255, 415, 580, "Zona us-east-1b", "az")
    rows = (
        (285, "subnet_pub", "Pública", ("10.0.1.0/24", "10.0.2.0/24"), "ruta 0.0.0.0/0 → IGW"),
        (475, "subnet_priv", "Privada de aplicación", ("10.0.11.0/24", "10.0.12.0/24"),
         "ruta 0.0.0.0/0 → NAT · S3 → endpoint"),
        (665, "subnet_priv", "Privada de datos", ("10.0.21.0/24", "10.0.22.0/24"), "sin ruta a Internet"),
    )
    xs = (60, 485)
    for y, kind, name, cidrs, route in rows:
        for i, x in enumerate(xs):
            s.frame(x, y, 385, 150, f"{name} {cidrs[i]}", kind)
            s.text(x + 12, y + 42, route, 14, color=MUTED)
    for i, x in enumerate(xs):
        if i == 0:
            s.box(x + 20, 345, 130, 60, "borde", "NAT", ["IP elástica"])
        s.box(x + 165, 345, 200, 60, "borde", "ALB · sg-alb", ["nodo de la zona"])
        s.box(x + 20, 535, 345, 60, "computo", "EC2 API · sg-api", ["contenedor en el puerto 8000"])
    s.box(80, 725, 345, 60, "datos", "RDS primaria · sg-rds", ["PostgreSQL 16, puerto 5432"])
    s.box(505, 725, 345, 60, "datos", "RDS standby · sg-rds", ["solo en producción (Multi-AZ)"])
    a, b = xs[0] + 300, xs[1] + 300
    s.arrow([(465, 204), (465, 240), (a, 240), (a, 345)])
    s.arrow([(465, 240), (b, 240), (b, 345)])
    s.label(600, 236, "TCP 443 (80 en la demo)", "start")
    s.arrow([(a, 405), (a, 535)], label="TCP 8000", lpos=(a + 8, 462))
    s.arrow([(b, 405), (b, 535)], label="TCP 8000", lpos=(b + 8, 462))
    s.arrow([(a, 595), (a, 725)], label="TCP 5432", lpos=(a - 74, 652))
    s.arrow([(560, 595), (560, 652), (420, 652), (420, 725)], label="TCP 5432 entre zonas", lpos=(430, 646))
    s.arrow([(425, 755), (505, 755)], "replica", both=True)
    cards = (
        (285, "sg-alb (balanceador)", ["Entrada: TCP 443 (80 en la demo) desde", "la lista de prefijos de CloudFront", "Salida: TCP 8000 hacia sg-api"]),
        (475, "sg-api (instancias de la API)", ["Entrada: TCP 8000 solo desde sg-alb", "Salida: 5432 hacia sg-rds; 443 hacia", "ECR, SSM y Secrets Manager por el NAT"]),
        (665, "sg-rds (base de datos)", ["Entrada: TCP 5432 solo desde sg-api", "Sin IP pública ni salida a Internet", "Sin puerto 22 en ninguna capa (SSM)"]),
    )
    for y, title, lines in cards:
        s.box(915, y, 360, 150, "gestion", title, lines)
    s.legend(905)
    s.save("c_red")


# ---------------------------------------------------------------- (d) Secuencia
def secuencia() -> None:
    s = Svg(1300, 900, "Flujo de una petición: sincronizar una sesión de entrenamiento",
            "POST /api/v1/sync desde la app; el servidor hace upsert idempotente por UUID")
    actors = [
        (110, "cliente", "App Android", "Room + WorkManager"),
        (330, "borde", "CloudFront + WAF", "TLS, filtro"),
        (550, "borde", "ALB", "elige destino sano"),
        (770, "computo", "API (EC2)", "zona a o b"),
        (990, "datos", "RDS PostgreSQL", "zona a"),
        (1190, "gestion", "CloudWatch", "logs y métricas"),
    ]
    for x, k, t, sub in actors:
        s.box(x - 95, 80, 190, 58, k, t, [sub], center=True)
        s.parts.append(f'<line x1="{x}" y1="138" x2="{x}" y2="705" stroke="#A9B0BC" stroke-width="1.2" stroke-dasharray="3 4"/>')

    def msg(y, a, b, text, style="traffic"):
        s.arrow([(a, y), (b, y)], style)
        s.label(min(a, b) + 10, y - 6, text, "start")

    def self_note(y, x, text):
        s.parts.append(f'<rect x="{x - 6}" y="{y - 14}" width="12" height="28" fill="#FCEFDF" stroke="#B0651B"/>')
        s.label(x + 14, y + 4, text, "start")

    n = 1
    steps = [
        ("self", 180, 110, "1. El socio termina la serie: se guarda en Room con UUID y estado «pendiente»"),
        ("msg", 235, (110, 330), "2. POST /api/v1/sync · HTTPS · Authorization: Bearer <JWT de acceso>"),
        ("self", 280, 330, "3. WAF: reglas gestionadas y límite de peticiones por IP"),
        ("msg", 330, (330, 550), "4. Reenvía al origen con la cabecera secreta"),
        ("msg", 380, (550, 770), "5. HTTP 8000 a una instancia sana"),
        ("self", 430, 770, "6. Valida firma, caducidad y tipo del JWT → usuario y gym_id"),
        ("msg", 485, (770, 990), "7. INSERT … ON CONFLICT (id) · TLS 5432"),
        ("msg", 530, (990, 770), "8. Filas confirmadas"),
        ("msg", 575, (770, 1190), "9. Log estructurado (driver awslogs)"),
        ("msg", 625, (770, 110), "10. 200 OK con los UUID aceptados"),
        ("self", 675, 110, "11. Marca como «sincronizado»; lo repetido no se duplica"),
    ]
    for kind, y, xs, text in steps:
        if kind == "self":
            self_note(y, xs, text)
        else:
            msg(y, xs[0], xs[1], text)
    s.parts.append('<rect x="40" y="712" width="1220" height="78" rx="6" fill="#F7F8FA" stroke="#C9CED6"/>')
    s.text(56, 735, "Caminos alternativos", 15, bold=True)
    s.text(56, 758, "· Sin conexión o 5xx: la app conserva lo pendiente y reintenta al abrir la pantalla Hoy y cada hora con WorkManager.", 14, color=MUTED)
    s.text(56, 780, "· 401 (acceso caducado a los 15 min): POST /auth/refresh rota el refresh token; si uno ya usado reaparece, se revocan todas las sesiones.", 14, color=MUTED)
    s.legend(840)
    s.save("d_secuencia")


# ---------------------------------------------------------------- (e) Demo
def demo() -> None:
    s = Svg(1300, 950, "Arquitectura desplegada en la demo con Terraform",
            "4 nodos (ALB, 2 EC2 en zonas distintas, RDS) y 2 servicios (API y PostgreSQL) que se comunican")
    s.box(40, 80, 250, 60, "cliente", "Equipo (portátil)", ["Terraform 1.x · AWS CLI · Docker"])
    s.box(330, 80, 260, 60, "cliente", "App, curl o navegador", ["https://<id>.cloudfront.net"])
    s.box(330, 175, 260, 55, "borde", "CloudFront (*.cloudfront.net)", ["HTTPS; WAF opcional (enable_waf)"])
    s.arrow([(460, 140), (460, 175)], label="HTTPS 443", lpos=(468, 162))
    s.box(640, 80, 300, 60, "gestion", "AWS Budgets (15 USD)", ["alertas al 50 % y al 100 %"])
    s.box(980, 80, 290, 60, "gestion", "SNS → correo del equipo", ["destino de alarmas y presupuesto"])
    s.arrow([(165, 140), (165, 255)], "mgmt", label="apply / destroy", lpos=(173, 215))

    s.frame(30, 255, 1240, 600, "Región AWS us-east-1", "region")
    s.text(1255, 280, "etiquetas Project=gymvisual · Env=demo", 14, color=MUTED, anchor="end")
    s.frame(50, 290, 880, 545, "VPC 10.0.0.0/16", "vpc")
    s.frame(70, 320, 410, 500, "Zona us-east-1a", "az")
    s.frame(500, 320, 410, 500, "Zona us-east-1b", "az")
    s.frame(85, 345, 380, 130, "Pública 10.0.1.0/24", "subnet_pub")
    s.frame(515, 345, 380, 130, "Pública 10.0.2.0/24", "subnet_pub")
    s.frame(85, 495, 380, 140, "Privada de aplicación 10.0.11.0/24", "subnet_priv")
    s.frame(515, 495, 380, 140, "Privada de aplicación 10.0.12.0/24", "subnet_priv")
    s.frame(85, 655, 380, 150, "Privada de datos 10.0.21.0/24", "subnet_priv")
    s.frame(515, 655, 380, 150, "Privada de datos 10.0.22.0/24", "subnet_priv")
    s.box(100, 372, 795, 50, "borde", "Nodo 1 · Application Load Balancer · sg-alb",
          ["target group HTTP 8000 · health check /api/v1/health"], center=True)
    s.box(100, 428, 170, 38, "borde", "NAT Gateway", [])
    s.box(530, 428, 200, 38, "borde", "Endpoint S3 (gateway)", [])
    s.box(100, 528, 350, 92, "computo", "Nodo 2 · EC2 t3.micro (1a)", ["Amazon Linux 2023 + Docker", "contenedor API · sg-api", "ASG mín. 2, máx. 4"])
    s.box(530, 528, 350, 92, "computo", "Nodo 3 · EC2 t3.micro (1b)", ["Amazon Linux 2023 + Docker", "contenedor API · sg-api", "ASG mín. 2, máx. 4"])
    s.box(100, 690, 350, 85, "datos", "Nodo 4 · RDS PostgreSQL 16", ["db.t3.micro, una zona (Multi-AZ", "activable con una variable) · sg-rds"])
    s.box(530, 700, 350, 60, "datos", "(sin standby en la demo)", ["subnet group cubre 1a y 1b"])
    s.arrow([(460, 230), (460, 372)], label="HTTP 80 + cabecera secreta", lpos=(468, 320))
    s.arrow([(380, 422), (380, 528)], label="HTTP 8000", lpos=(388, 490))
    s.arrow([(810, 422), (810, 528)], label="HTTP 8000", lpos=(818, 490))
    s.arrow([(380, 620), (380, 690)], label="5432 TLS", lpos=(310, 682))
    s.arrow([(600, 620), (600, 648), (420, 648), (420, 690)], label="5432 TLS · conexión entre zonas", lpos=(440, 643), color="#B0651B")
    s.box(960, 300, 290, 62, "computo", "Amazon ECR", ["imagen gymvisual-api"])
    s.box(960, 380, 290, 62, "datos", "Amazon S3 (logos)", ["cifrado, sin acceso público"])
    s.box(960, 460, 290, 62, "gestion", "Secrets Manager", ["contraseña de RDS · GV_SECRET_KEY"])
    s.box(960, 540, 290, 62, "gestion", "CloudWatch", ["logs awslogs, 5 alarmas, dashboard"])
    s.box(960, 620, 290, 62, "gestion", "IAM: rol de instancia", ["mínimo privilegio, sin llaves"])
    s.box(960, 700, 290, 62, "gestion", "SSM Session Manager", ["acceso a nodos sin puerto 22"])
    s.arrow([(880, 555), (920, 555), (920, 331), (960, 331)])
    s.arrow([(920, 411), (960, 411)])
    s.arrow([(920, 491), (960, 491)])
    s.arrow([(880, 590), (960, 571)])
    s.arrow([(960, 731), (880, 600)], "mgmt")
    s.arrow([(1250, 571), (1262, 571), (1262, 160), (1240, 160), (1240, 140)], "mgmt", label="alarma", lpos=(1200, 200))
    s.legend(895)
    s.save("e_demo")


if __name__ == "__main__":
    as_is()
    to_be()
    red()
    secuencia()
    demo()
