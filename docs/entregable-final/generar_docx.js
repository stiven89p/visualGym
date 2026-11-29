/*
 * Genera GYMVISUAL_Entregable_Final.docx (documento final de Infraestructura de TI).
 *
 * Uso (desde docs/entregable-final):
 *   npm install            # una vez: instala la librería docx
 *   node generar_docx.js   # escribe GYMVISUAL_Entregable_Final.docx
 *   powershell -ExecutionPolicy Bypass -File exportar_pdf.ps1   # actualiza la tabla de contenido y exporta el PDF
 *
 * Evidencias: cada marcador [EVIDENCIA: ...] se reemplaza solo por la imagen
 * evidencias/<archivo>.png cuando ese archivo existe. Los fragmentos de IaC se leen de
 * infra/terraform/ si existe; si no, queda un marcador.
 *
 * Marcado en los textos: **negrita**, ~cursiva~, `código`.
 */
const fs = require("fs");
const path = require("path");
const {
  AlignmentType, BorderStyle, Document, Footer, HeadingLevel, ImageRun, LevelFormat, Packer,
  PageBreak, PageNumber, Paragraph, ShadingType, Table, TableCell, TableOfContents, TableRow,
  TabStopType, TextRun, WidthType, VerticalAlign,
} = require("docx");

const ROOT = path.resolve(__dirname, "..", "..");
const HERE = __dirname;
const DIAG = path.join(HERE, "diagramas");
const EVID = path.join(HERE, "evidencias");
const TF = path.join(ROOT, "infra", "terraform");

const FONT = "Arial";
const MONO = "Consolas";
const BODY = 22; // 11 pt
const SMALL = 19; // 9,5 pt en tablas y pies
const CONTENT_W = 9360; // 6,5 in en DXA (carta con márgenes de 2,54 cm)
const ACCENT = "1F3A5F";

// ------------------------------------------------------------------ utilidades de texto
function runs(text, opts = {}) {
  const out = [];
  const parts = String(text).split(/(\*\*[^*]+\*\*|~[^~]+~|`[^`]+`)/);
  parts.forEach((part, idx) => {
    if (!part) return;
    const base = { font: FONT, size: opts.size || BODY, color: opts.color, bold: opts.bold, italics: opts.italics };
    const marked = idx % 2 === 1; // los índices impares son lo que capturó la expresión
    if (marked && part.startsWith("**")) out.push(new TextRun({ ...base, text: part.slice(2, -2), bold: true }));
    else if (marked && part.startsWith("~")) out.push(new TextRun({ ...base, text: part.slice(1, -1), italics: true }));
    else if (marked && part.startsWith("`"))
      out.push(new TextRun({ ...base, text: part.slice(1, -1), font: MONO, size: (opts.size || BODY) - 2 }));
    else out.push(new TextRun({ ...base, text: part }));
  });
  return out;
}

const blocks = [];
const add = (...xs) => blocks.push(...xs);

function H1(t, o = {}) {
  add(new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: !!o.newPage, children: [new TextRun({ text: t })] }));
}
function H2(t) {
  add(new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t })] }));
}
function P(t, o = {}) {
  add(new Paragraph({ children: runs(t, o), alignment: o.center ? AlignmentType.CENTER : AlignmentType.JUSTIFIED, spacing: { after: 120 } }));
}
function B(items) {
  for (const it of items)
    add(new Paragraph({ numbering: { reference: "vinetas", level: 0 }, children: runs(it), spacing: { after: 60 } }));
}
function N(items) {
  const ref = `num${++numCounter}`;
  numberingConfigs.push({
    reference: ref,
    levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 360, hanging: 360 } } } }],
  });
  for (const it of items)
    add(new Paragraph({ numbering: { reference: ref, level: 0 }, children: runs(it), spacing: { after: 60 } }));
}
let numCounter = 0;
const numberingConfigs = [
  {
    reference: "vinetas",
    levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 360, hanging: 260 } } } }],
  },
];

let tableNo = 0;
let figNo = 0;
const border = { style: BorderStyle.SINGLE, size: 4, color: "B8C0CC" };
const borders = { top: border, bottom: border, left: border, right: border };

function T(caption, headers, rows, widthsPct, o = {}) {
  tableNo += 1;
  add(new Paragraph({
    keepNext: true,
    spacing: { before: 120, after: 60 },
    children: [new TextRun({ text: `Tabla ${tableNo}. `, bold: true, font: FONT, size: SMALL }), ...runs(caption, { size: SMALL, italics: true })],
  }));
  const total = widthsPct.reduce((a, b) => a + b, 0);
  const widths = widthsPct.map((w) => Math.round((w / total) * CONTENT_W));
  widths[widths.length - 1] += CONTENT_W - widths.reduce((a, b) => a + b, 0);
  const mkCell = (txt, i, header, shade) =>
    new TableCell({
      borders,
      width: { size: widths[i], type: WidthType.DXA },
      shading: header ? { fill: "DCE3EC", type: ShadingType.CLEAR, color: "auto" } : shade ? { fill: shade, type: ShadingType.CLEAR, color: "auto" } : undefined,
      margins: { top: 50, bottom: 50, left: 90, right: 90 },
      verticalAlign: VerticalAlign.CENTER,
      children: String(txt).split("\n").map((line) => new Paragraph({
        spacing: { after: 0, line: 240 },
        alignment: o.right && o.right.includes(i) && !header ? AlignmentType.RIGHT : AlignmentType.LEFT,
        children: runs(line, { size: SMALL, bold: header }),
      })),
    });
  const trs = [new TableRow({ tableHeader: true, cantSplit: true, children: headers.map((h, i) => mkCell(h, i, true)) })];
  rows.forEach((r, ri) => {
    const shade = o.totalRows && o.totalRows.includes(ri) ? "EEF1F5" : undefined;
    trs.push(new TableRow({ cantSplit: true, children: r.map((c, i) => mkCell(c, i, false, shade)) }));
  });
  add(new Table({ width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: widths, rows: trs }));
  add(new Paragraph({ spacing: { after: 80 }, children: [] }));
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}

function FIG(file, caption, widthIn = 6.3) {
  figNo += 1;
  const full = path.join(DIAG, file);
  const { w, h } = pngSize(full);
  const wpx = Math.round(widthIn * 96);
  add(new Paragraph({
    alignment: AlignmentType.CENTER,
    keepNext: true,
    spacing: { before: 120, after: 40 },
    children: [new ImageRun({ type: "png", data: fs.readFileSync(full), transformation: { width: wpx, height: Math.round((wpx * h) / w) },
      altText: { title: caption, description: caption, name: file } })],
  }));
  add(new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 160 },
    children: [new TextRun({ text: `Figura ${figNo}. `, bold: true, font: FONT, size: SMALL }), ...runs(caption, { size: SMALL, italics: true })],
  }));
  return figNo;
}

function CODE(lines, size = 16) {
  const arr = Array.isArray(lines) ? lines : String(lines).replace(/\r/g, "").split("\n");
  arr.forEach((ln, i) =>
    add(new Paragraph({
      shading: { fill: "F4F5F7", type: ShadingType.CLEAR, color: "auto" },
      spacing: { after: i === arr.length - 1 ? 140 : 0, line: 240 },
      keepLines: true,
      keepNext: i < arr.length - 1 && arr.length < 30,
      indent: { left: 120, right: 120 },
      children: [new TextRun({ text: ln.replace(/\t/g, "  ") || " ", font: MONO, size })],
    })),
  );
}

let evidNo = 0;
const pendientes = [];
function EVIDENCIA(texto, archivo, num, widthIn = 5.8, maxH = 520) {
  evidNo += 1;
  const id = `E${num}`;
  const full = path.join(EVID, archivo);
  if (fs.existsSync(full)) {
    const { w, h } = pngSize(full);
    let wpx = Math.round(widthIn * 96);
    let hpx = Math.round((wpx * h) / w);
    if (hpx > maxH) { hpx = maxH; wpx = Math.round((hpx * w) / h); }
    add(new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 80, after: 40 },
      children: [new ImageRun({ type: "png", data: fs.readFileSync(full), transformation: { width: wpx, height: hpx },
        altText: { title: texto, description: texto, name: archivo } })] }));
    add(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 140 },
      children: [new TextRun({ text: `Evidencia ${id}. `, bold: true, font: FONT, size: SMALL }), ...runs(texto, { size: SMALL, italics: true })] }));
  } else {
    pendientes.push(`${id} ${archivo}: ${texto}`);
    add(new Paragraph({
      shading: { fill: "FFF4D6", type: ShadingType.CLEAR, color: "auto" },
      border: { left: { style: BorderStyle.SINGLE, size: 18, color: "C8961E", space: 6 } },
      spacing: { before: 60, after: 120 },
      indent: { left: 120 },
      children: [new TextRun({ text: `[EVIDENCIA ${id}: ${texto.replace(/`/g, "")}]`, bold: true, font: FONT, size: SMALL }),
        new TextRun({ text: `  Archivo esperado: evidencias/${archivo}`, font: FONT, size: SMALL, color: "6B5A2E" })],
    }));
  }
}

function MARCADOR(texto) {
  pendientes.push(`Marcador: ${texto}`);
  add(new Paragraph({
    shading: { fill: "FFF4D6", type: ShadingType.CLEAR, color: "auto" },
    border: { left: { style: BorderStyle.SINGLE, size: 18, color: "C8961E", space: 6 } },
    spacing: { before: 60, after: 120 }, indent: { left: 120 },
    children: [new TextRun({ text: `[${texto}]`, bold: true, font: FONT, size: SMALL })],
  }));
}

// Extrae de infra/terraform/<archivo> el bloque que empieza en la línea que contiene `cabecera`.
function fragmento(archivo, cabecera, maxLineas = 28) {
  const full = path.join(TF, archivo);
  if (!fs.existsSync(full)) {
    MARCADOR(`FRAGMENTO IaC pendiente: infra/terraform/${archivo} → ${cabecera}`);
    return false;
  }
  const lines = fs.readFileSync(full, "utf8").replace(/\r/g, "").split("\n");
  const start = lines.findIndex((l) => l.includes(cabecera));
  if (start < 0) {
    MARCADOR(`FRAGMENTO IaC pendiente: no se encontró «${cabecera}» en infra/terraform/${archivo}`);
    return false;
  }
  let depth = 0;
  const out = [];
  for (let i = start; i < lines.length; i++) {
    out.push(lines[i]);
    depth += (lines[i].match(/{/g) || []).length - (lines[i].match(/}/g) || []).length;
    if (depth <= 0 && i > start) break;
  }
  const shown = out.length > maxLineas ? [...out.slice(0, maxLineas - 1), "  # … (bloque completo en el anexo B)"] : out;
  add(new Paragraph({ keepNext: true, spacing: { before: 60, after: 40 },
    children: runs(`\`infra/terraform/${archivo}\``, { size: SMALL }) }));
  CODE(shown, 15);
  return true;
}

function pageBreak() {
  add(new Paragraph({ children: [new PageBreak()] }));
}

// Evidencias del capítulo 11: inline = va en el capítulo; el resto va al anexo C.
const EVS = [
  { f: "evid_01_terraform_apply.png", t: "Salida de `terraform apply` con el resumen de recursos y los `outputs` (URL de CloudFront, endpoint de RDS)" },
  { f: "evid_02_vpc_subredes.png", t: "Consola de VPC: la VPC 10.0.0.0/16 y sus seis subredes en us-east-1a y us-east-1b" },
  { f: "evid_03_ec2_dos_zonas.png", t: "Consola de EC2: dos instancias t3.micro en servicio, una en cada zona, sin IP pública" },
  { f: "evid_04_target_group.png", t: "Target group del ALB con los dos destinos en estado healthy" },
  { f: "evid_05_rds.png", t: "Consola de RDS: PostgreSQL 16 disponible en us-east-1a, cifrada y sin acceso público" },
  { f: "evid_06_security_groups.png", t: "Reglas de sg-alb, sg-api y sg-rds (`aws ec2 describe-security-groups`)" },
  { f: "evid_07_curl_zonas.png", t: "`curl` repetido a la URL de CloudFront: `instancia` y `zona` alternan entre us-east-1a y us-east-1b, siempre con `database: ok`", inline: true },
  { f: "evid_08_api_rds_entre_zonas.png", t: "Sesión de SSM en la instancia de us-east-1b consultando RDS en us-east-1a, con la IP privada 10.0.21.x del destino", inline: true },
  { f: "evid_09_cloudwatch_logs.png", t: "CloudWatch Logs: registros de las dos instancias en el mismo grupo, un stream por instancia" },
  { f: "evid_10_alarmas.png", t: "Alarmas de CloudWatch en estado OK y dashboard con peticiones y nodos sanos" },
  { f: "evid_11_app_android.png", t: "App Android (APK con `-PapiBaseUrl` apuntando a CloudFront): inicio de sesión, marca del gimnasio y sincronización", inline: true },
  { f: "evid_12_costo.png", t: "Cost Explorer filtrado por la etiqueta Project=gymvisual y estado del presupuesto de US$15" },
  { f: "evid_13_destroy.png", t: "Salida de `terraform destroy` y consulta por etiqueta vacía (`aws resourcegroupstaggingapi get-resources`)" },
];

// ================================================================== CONTENIDO
// ---------------------------------------------------------------- 1. Resumen
H1("1. Resumen ejecutivo", { newPage: true });
P("GYMVISUAL es un SaaS multi-tenant para gimnasios pequeños y medianos de Colombia: el entrenador asigna rutinas desde un panel web, el socio entrena con una app Android con la marca de su gimnasio y registra sus series aunque no tenga señal, y el administrador ve asistencia y adherencia. El piloto (un gimnasio universitario, unos 400 socios) corre en un único PC en la oficina del equipo, con respaldo semanal en un disco USB: un punto único de falla con pérdida posible de hasta siete días de datos.");
P("Este documento consolida el diseño de la infraestructura para el año 1 (25 gimnasios, 6.000 socios, unas 60 peticiones por segundo en hora pico) y su automatización. La arquitectura objetivo vive en la nube pública de AWS (us-east-1), en una VPC con subredes públicas, de aplicación y de datos en dos zonas de disponibilidad: CloudFront y AWS WAF en el borde, un Application Load Balancer, la API en instancias EC2 de un Auto Scaling Group y PostgreSQL en Amazon RDS Multi-AZ. La app es offline-first: el teléfono guarda cada serie con un UUID propio y la sincroniza con `POST /api/v1/sync`, que es idempotente, así que una caída del servidor no interrumpe el entrenamiento.");
P("El costo estimado de producción es de **US$190,20 al mes** (unos US$0,032 por socio, frente a US$0,32 del piloto). El objetivo de disponibilidad es 99,9 %, con un RTO de unos 30 segundos ante la caída de una instancia y un RPO de cero ante la falla de una zona. La seguridad combina grupos de seguridad encadenados (sg-alb → sg-api → sg-rds), acceso sin SSH, cifrado con KMS, secretos en Secrets Manager y la autenticación propia de la app (argon2, JWT y refresh tokens rotados), con aislamiento por gimnasio verificado con pruebas automáticas.");
P("Toda la infraestructura se describe con Terraform. Para demostrarlo se desplegó en AWS una versión reducida con cuatro nodos (ALB, dos EC2 en zonas distintas y RDS) en la que la API de la zona b consulta la base de la zona a; el capítulo 11 recoge las evidencias, los puertos y el costo real de la prueba.");

// ---------------------------------------------------------------- 2. Negocio
H1("2. Modelo de negocio");
H2("2.1 Descripción del negocio");
P("Los gimnasios de barrio y las cadenas pequeñas compiten con las grandes cadenas por retener al socio, pero no tienen presupuesto para una app propia. GYMVISUAL les entrega una plataforma lista con tres piezas que comparten un solo backend:");
B([
  "**App Android del socio** (Kotlin, Jetpack Compose, Room): muestra la rutina de hoy, registra peso y repeticiones de cada serie sin conexión y enseña el progreso. Lleva el nombre, el logo y el color del gimnasio.",
  "**Panel web** (FastAPI con Jinja2 y HTMX): el entrenador gestiona ejercicios y planes y los asigna; el administrador ve el resumen, los socios inactivos, envía avisos y cambia la marca de la app.",
  "**API** (FastAPI, SQLAlchemy y PostgreSQL 16): una sola base para todos los gimnasios, con los datos separados por `gym_id`.",
]);
P("El socio se inscribe solo con el código de su gimnasio (por ejemplo `DEMO01`), lo que reduce la implantación a una tarde: el gimnasio reparte el código y sus socios descargan la app.");
H2("2.2 Modelo de ingresos");
P("Paga el gimnasio, no el socio. La suscripción es mensual y depende del número de socios activos:");
T("Planes de suscripción (precios en pesos colombianos).", ["Plan", "Socios activos", "Precio mensual", "Incluye"], [
  ["Básico", "Hasta 150", "$149.000", "App con la marca del gimnasio, rutinas y progreso"],
  ["Pro", "Hasta 500", "$279.000", "Lo anterior, más panel de entrenadores y reportes"],
  ["Plus", "Hasta 1.200", "$449.000", "Lo anterior, más varias sedes y soporte prioritario"],
], [12, 18, 18, 52]);
P("Con 25 gimnasios y un plan medio de unos $250.000, el ingreso del año 1 ronda $6.250.000 al mes (unos US$1.560 con un supuesto de $4.000 por dólar). La infraestructura de producción equivale a cerca del 12 % de ese ingreso.");
H2("2.3 Tipo de servicio");
P("Según las definiciones de NIST (Mell y Grance, 2011), GYMVISUAL **vende SaaS**: el gimnasio usa la aplicación por suscripción sin administrar servidores, base de datos ni actualizaciones, y una sola instancia lógica atiende a todos los clientes (multi-tenant). Para construirlo **usa una mezcla de IaaS y PaaS** de AWS:");
B([
  "**IaaS**: VPC, subredes, EC2 y volúmenes EBS. El equipo elige la imagen (Amazon Linux 2023), instala Docker desde el ~user data~ y es responsable de los parches del sistema operativo, que aplica reemplazando instancias desde la plantilla de lanzamiento.",
  "**PaaS y servicios gestionados**: Amazon RDS (motor, parches, backups y failover), Application Load Balancer, CloudFront, S3, Secrets Manager y CloudWatch.",
]);
P("En el segundo corte la API iba a correr en Elastic Beanstalk; ahora corre en un Auto Scaling Group de EC2 definido en Terraform. Beanstalk crea por debajo el mismo ASG y el mismo balanceador y no cobra aparte, así que el costo no cambia; a cambio, describirlos de forma explícita da control sobre la red, los grupos de seguridad y el arranque de cada nodo, y deja toda la infraestructura en una sola herramienta.");
H2("2.4 Benchmarking");
T("Comparación con la competencia.", ["Competidor", "Enfoque", "Precio de referencia", "Limitación para un gimnasio pequeño en Colombia"], [
  ["ABC Glofox", "Gestión de estudios, app de marca", "Solo por cotización", "Pensado para estudios con presupuesto alto"],
  ["ABC Trainerize", "Entrenamiento y coaching", "Studio Plus ~US$248/mes (500 socios); app de marca aparte", "En dólares y caro para un gimnasio de barrio"],
  ["Virtuagym", "Gestión y coaching", "Desde ~€19/mes (20 clientes), crece con los clientes", "El precio escala rápido y está en euros"],
  ["AgendaPro", "Agenda, membresías, cobros", "Suscripción con prueba gratis", "Fuerte en lo administrativo, débil en rutinas y progreso"],
  ["Hevy, Strong, JEFIT, Fitbod", "Registro personal del usuario", "Freemium", "No conectan al socio con su gimnasio ni con su entrenador"],
], [17, 22, 27, 34]);
H2("2.5 Oferta de valor");
B([
  "**Marca del gimnasio incluida en todos los planes**, sin el recargo que cobran las suites internacionales.",
  "**Precio en pesos y por tamaño**: un gimnasio de 150 socios paga una fracción de una suite en dólares.",
  "**Funciona sin conexión**: el socio entrena en un sótano sin señal y nada se pierde ni se duplica al sincronizar.",
  "**Enfoque en el entrenamiento**: rutinas asignadas, adherencia y avisos a socios inactivos, que es lo que retiene al socio.",
  "**Implantación en un día y soporte en español.**",
]);

// ---------------------------------------------------------------- 3. Arquitectura
H1("3. Arquitectura de infraestructura");
H2("3.1 Situación actual (AS-IS)");
P("Durante el piloto, la API y PostgreSQL corren en un PC de la oficina (Core i5, 16 GB de RAM, Ubuntu Server) detrás del router del proveedor de Internet, que redirige solo el puerto 443. Un UPS da unos 15 minutos de autonomía y la base se copia a mano, una vez por semana, a un disco USB guardado junto al servidor (figura 1). Los problemas son:");
B([
  "**Punto único de falla**: si falla el PC, el disco, el router, la energía o el Internet de la oficina, el servicio cae para todos.",
  "**Respaldo débil**: la copia semanal puede perder hasta 7 días, y el disco está en el mismo sitio que el servidor.",
  "**No escala**: un equipo no aguanta varios gimnasios en hora pico y comprar hardware tarda semanas.",
  "**Seguridad limitada**: API y base en el mismo equipo, sin segmentación, sin cifrado en reposo y sin monitoreo.",
  "**Operación presencial**: reiniciar, actualizar o restaurar exige estar en la oficina.",
]);
H2("3.2 Escenario de crecimiento");
T("Crecimiento previsto.", ["Momento", "Gimnasios", "Socios activos", "Peticiones en hora pico"], [
  ["Hoy (piloto)", "1", "400", "~5 por segundo"],
  ["Año 1", "25", "6.000", "~60 por segundo"],
  ["Año 3 (proyección)", "120", "30.000", "~300 por segundo"],
], [28, 18, 24, 30]);
P("La carga es muy desigual: picos de 5:00 a 8:00 a. m. y de 5:00 a 9:00 p. m., y casi cero en la madrugada. El negocio exige servicio desde las 5 a. m., datos de cada gimnasio separados y cero pérdidas en el historial de los socios.");
H2("3.3 Arquitectura objetivo (TO-BE) y topología");
P("La topología tiene tres capas en dos zonas (figuras 2 y 3). El tráfico entra por CloudFront y AWS WAF, que lo reenvía al ALB con una cabecera secreta; el ALB reparte entre las instancias de la API en subredes privadas, que salen a Internet por un NAT Gateway, y la base primaria y su réplica síncrona viven en subredes de datos sin ruta a Internet. S3 se alcanza por un endpoint gateway, sin pasar por el NAT.");
P("Escalamiento: el ASG mantiene un mínimo de dos instancias t3.small (una por zona) y una política de seguimiento de objetivo que añade instancias, hasta seis, para mantener la CPU media en 60 %. Para el año 3 se prevén instancias t3.medium (hasta 10), RDS db.m6g.large Multi-AZ con una réplica de lectura para reportes, unos 600 GB en S3 y evaluar la región de São Paulo si se entra a otros países.");
H2("3.4 Modelo de despliegue y justificación");
P("Se elige **nube pública con el borde en el teléfono**. No es un modelo híbrido, porque tras la migración no queda infraestructura propia: el PC del piloto se apaga. Lo que sí queda fuera de la nube es la lógica de borde de la app: Room guarda la rutina y las series en el teléfono, y WorkManager las envía cuando hay red. Esa combinación da elasticidad y pago por uso en el servidor (Mell y Grance, 2011) y continuidad en el gimnasio aunque falle la conexión.");
T("Alternativas de despliegue consideradas.", ["Modelo", "Ventaja", "Por qué se descarta o se elige"], [
  ["On-premise (actual)", "Sin factura mensual de nube", "Exigiría duplicar servidores, un segundo sitio y personal de guardia; más caro que la nube a 6.000 socios"],
  ["Híbrido", "Reutiliza el PC", "Mantiene el punto único de falla y añade una VPN y dos operaciones distintas"],
  ["Nube pública + borde en el teléfono", "Dos zonas, servicios gestionados, OPEX", "**Elegido**: cumple 99,9 % y RPO ≈ 0; el teléfono cubre las caídas de red"],
], [22, 28, 50]);
P("La región es **us-east-1** (Norte de Virginia) por tener los precios más bajos y todos los servicios necesarios; la latencia desde Colombia es aceptable para una app que de todos modos registra en local. El diseño sigue los pilares del AWS Well-Architected Framework, en especial fiabilidad (varias zonas, recuperación automática) y seguridad (Amazon Web Services [AWS], 2024a, 2024b).");

// ---------------------------------------------------------------- 4. Componentes y costos
H1("4. Componentes y costos: infraestructura actual frente a la nueva");
H2("4.1 Componentes");
T("Cada necesidad del negocio, cómo se cubre hoy y cómo se cubre en AWS.", ["Necesidad", "Actual (piloto)", "Nuevo (AWS)", "Justificación"], [
  ["Correr la API", "PC único con la API", "EC2 t3.small en un Auto Scaling Group (mín. 2, máx. 6), Docker, imagen en ECR", "Reemplaza nodos caídos y crece en los picos; t3 admite ráfagas de CPU"],
  ["Repartir tráfico", "Router con 443 redirigido", "Application Load Balancer en dos zonas", "Health checks cada 10 s; deja de enviar a nodos enfermos"],
  ["Base de datos", "PostgreSQL en el mismo PC", "RDS PostgreSQL 16 Multi-AZ, db.t3.small, 50 GB gp3", "Réplica síncrona, backups y restauración a un punto en el tiempo"],
  ["Respaldo", "Disco USB semanal", "Backups de RDS (7 días), snapshot diario copiado a us-east-2, S3 versionado", "Copias automáticas y fuera del sitio"],
  ["Borde y protección", "Firewall del router", "CloudFront + AWS WAF, Route 53", "TLS, reglas gestionadas, límite por IP"],
  ["Red", "Red plana de la oficina", "VPC con 6 subredes, NAT Gateway, endpoint S3", "Servidores y datos sin exposición a Internet"],
  ["Archivos", "Disco local", "Amazon S3 (logos, fotos, respaldos)", "Durable; compartido por todas las instancias"],
  ["Secretos y llaves", "Archivo .env en el PC", "Secrets Manager + KMS", "Credenciales fuera del código y datos cifrados"],
  ["Monitoreo", "Ninguno", "CloudWatch, SNS, CloudTrail", "Métricas, logs, alarmas y auditoría"],
  ["Autenticación", "Propia (argon2 + JWT)", "La misma, sin cambios", "Ya probada; Cognito queda como evolución (capítulo 6)"],
], [15, 17, 33, 35]);
H2("4.2 Costo mensual actual (on-premise, 400 socios)");
T("Costo del piloto; el hardware se deprecia a 36 meses.", ["Componente", "Cálculo", "USD/mes"], [
  ["PC servidor", "US$600 / 36 meses", "16,70"],
  ["UPS 1 kVA", "US$90 / 36 meses", "2,50"],
  ["Router empresarial", "US$60 / 36 meses", "1,70"],
  ["Disco externo 2 TB", "US$70 / 36 meses", "1,90"],
  ["Internet de fibra con IP fija", "Plan empresarial", "40,00"],
  ["Energía", "~100 W continuos ≈ 73 kWh/mes", "15,00"],
  ["Mantenimiento", "8 h/mes × US$6/h", "48,00"],
  ["**Total**", "", "**≈ 126,00**"],
], [35, 45, 20], { right: [2], totalRows: [7] });
H2("4.3 Costo mensual de la nueva infraestructura (AWS, año 1: 6.000 socios)");
P("Valores estimados con la AWS Pricing Calculator (bajo demanda, us-east-1, sin pago inicial). Frente al segundo corte, EC2 pasa a un Auto Scaling Group propio con el mismo costo (Beanstalk no cobraba aparte), sale Amazon Cognito (US$0; la autenticación es propia) y entra Amazon ECR para la imagen de la API.");
T("Costo estimado de producción en AWS.", ["Servicio", "Configuración", "USD/mes"], [
  ["Amazon RDS for PostgreSQL", "db.t3.small Multi-AZ, 50 GB gp3, backups de 7 días", "64,06"],
  ["Amazon VPC", "1 NAT Gateway (~50 GB procesados) + 3 IPv4 públicas (ALB en 2 zonas y NAT); endpoint S3 gratis", "46,05"],
  ["Amazon EC2 (Auto Scaling Group)", "2 × t3.small Linux al 100 % (2 × 730 h × US$0,0208) + 20 GB gp3 por instancia", "33,57"],
  ["Elastic Load Balancing", "1 ALB, 0,15 GB/h, 20 peticiones/s", "17,60"],
  ["AWS WAF", "1 web ACL, 1 regla propia, 3 grupos gestionados, 10 M de peticiones", "15,00"],
  ["Amazon CloudWatch", "10 métricas, 5 GB de logs, 1 dashboard, 10 alarmas", "6,52"],
  ["Amazon S3", "100 GB Standard, 100.000 PUT, 1.000.000 GET", "3,20"],
  ["AWS Secrets Manager", "3 secretos, 100.000 llamadas", "1,70"],
  ["AWS KMS", "1 llave del cliente, 100.000 peticiones", "1,30"],
  ["Amazon Route 53", "1 zona alojada, 1 M de consultas", "0,90"],
  ["Amazon CloudFront", "100 GB de salida (dentro del nivel gratuito), 10 GB al origen", "0,20"],
  ["Amazon ECR", "1 GB de imágenes almacenadas", "0,10"],
  ["Auto Scaling / Cognito", "Sin costo propio / ya no se usa", "0,00"],
  ["**Total mensual**", "", "**190,20**"],
  ["**Total 12 meses**", "", "**2.282,40**"],
], [27, 56, 17], { right: [2], totalRows: [13, 14] });
P("El total es la base con dos instancias. Cada hora extra de una t3.small en pico cuesta US$0,0208: si el ASG añade una instancia durante las 7 horas pico diarias, suma unos US$4,40 al mes.");
H2("4.4 Comparación");
T("Piloto on-premise frente a AWS.", ["Criterio", "On-premise actual", "AWS (año 1)"], [
  ["Costo mensual", "≈ US$126", "US$190,20"],
  ["Socios que soporta", "~400 (un equipo)", "6.000; hasta 30.000 sin cambiar la arquitectura"],
  ["Costo por socio al mes", "≈ US$0,32", "≈ US$0,032 (unas 10 veces menos)"],
  ["Disponibilidad", "Un equipo, sin redundancia", "Dos zonas, conmutación automática; objetivo 99,9 %"],
  ["Indisponibilidad tolerada", "Sin objetivo (una avería puede durar días)", "≤ 43,8 min/mes (≈ 8,8 h/año)"],
  ["Pérdida máxima de datos", "Hasta 7 días", "≈ 0 (falla de zona) a 5 min (error humano)"],
  ["Modelo financiero", "CAPEX: compra de hardware", "OPEX: pago mensual por uso"],
  ["Tiempo para crecer", "Semanas", "Minutos (Auto Scaling)"],
], [26, 34, 40]);
P("Los rubros mayores son RDS Multi-AZ (34 %) y la red con NAT e IP públicas (24 %): es el precio de la alta disponibilidad y del aislamiento. Ofrecer lo mismo on-premise exigiría duplicar servidores, un segundo sitio y guardias, por encima de US$190 al mes.");

// ---------------------------------------------------------------- 5. Diagramas
H1("5. Diagramas de arquitectura y topología de red");
P("Todos los diagramas son propios y usan la misma notación, con la leyenda al pie de cada uno: el color de la caja indica el tipo de recurso (cliente, borde y red, cómputo, datos, seguridad y gestión); la línea sólida es tráfico de peticiones, la discontinua es réplica o copia de respaldo y la punteada es gestión o aprovisionamiento; el marco verde discontinuo es la VPC y el gris discontinuo, una zona de disponibilidad. Las fuentes SVG y el script que las genera están en `docs/entregable-final/diagramas/`.");
H2("5.1 Situación actual");
P("La figura 1 resalta en rojo los tres puntos únicos de falla del piloto: el router, el PC que aloja API y base, y el disco USB que guarda la única copia en la misma oficina.");
FIG("a_as_is.png", "Arquitectura AS-IS del piloto: puntos únicos de falla resaltados en rojo.", 6.5);
H2("5.2 Arquitectura de producción");
P("En la figura 2 cada capa está duplicada en las dos zonas salvo el NAT Gateway, que es único por costo (riesgo residual del capítulo 10). La API de la zona b llega a la base primaria de la zona a: ese tráfico entre zonas es normal en Multi-AZ y es el mismo que se demuestra en el despliegue. Los servicios regionales (S3, ECR, Secrets Manager, CloudWatch, IAM y Systems Manager) quedan fuera de la VPC.");
FIG("b_to_be.png", "Arquitectura TO-BE de producción en dos zonas de disponibilidad.", 6.2);
H2("5.3 Topología de red");
P("La figura 3 es la vista de red de la misma arquitectura: tres pares de subredes /24 dentro de 10.0.0.0/16, sus tablas de rutas y las reglas de cada grupo de seguridad. Cada grupo solo admite tráfico del grupo anterior y en el puerto exacto, ninguna capa abre el puerto 22 y solo las subredes públicas tienen ruta al Internet Gateway.");
FIG("c_red.png", "Topología de red: CIDR de las subredes, rutas y reglas de sg-alb, sg-api y sg-rds.", 6.1);
H2("5.4 Flujo de una petición");
P("La figura 4 sigue una sincronización desde que el socio termina una serie hasta que el servidor la confirma, con los dos caminos alternativos que más importan: sin conexión y con el token de acceso caducado.");
FIG("d_secuencia.png", "Secuencia de una petición de sincronización, del teléfono a la base de datos.", 6.1);
H2("5.5 Arquitectura desplegada en la demostración");
P("La figura 5 es la versión reducida que se desplegó con Terraform: los mismos CIDR y grupos de seguridad, con instancias t3.micro, RDS en una sola zona (Multi-AZ activable con una variable), CloudFront con su certificado por defecto y el WAF opcional. Numera los cuatro nodos y marca en naranja la conexión entre zonas.");
FIG("e_demo.png", "Arquitectura desplegada en la demostración con Terraform.", 6.2);

// ---------------------------------------------------------------- 6. Seguridad
H1("6. Seguridad");
H2("6.1 Modelo de responsabilidad compartida");
P("AWS protege la infraestructura que ejecuta sus servicios y el cliente protege lo que construye encima; la frontera depende del tipo de servicio (AWS, s.f.-f). Al pasar de Beanstalk a EC2, el sistema operativo de las instancias queda del lado de GYMVISUAL.");
T("Reparto de responsabilidades en GYMVISUAL.", ["Responsable", "Qué le toca", "Ejemplo en GYMVISUAL"], [
  ["AWS: seguridad ~de~ la nube", "Centros de datos, hardware, red física, hipervisor, software de los servicios gestionados", "El servidor físico de RDS y el motor PostgreSQL parcheado por AWS"],
  ["Compartida", "AWS publica parches e imágenes; GYMVISUAL decide cuándo aplicarlos y cómo configurar", "Ventana de mantenimiento de RDS (domingo 2:00–3:00 a. m.); nueva AMI de Amazon Linux 2023 en la plantilla de lanzamiento"],
  ["GYMVISUAL: seguridad ~en~ la nube", "Sistema operativo de EC2, imagen Docker, código, IAM, grupos de seguridad, cifrado, datos de los socios", "Que un gimnasio no vea los socios de otro; que el bucket no sea público; que no haya puerto 22 abierto"],
], [22, 40, 38]);
H2("6.2 Identidad y acceso a AWS (IAM)");
B([
  "**Cuenta raíz** con MFA y sin llaves de acceso; no se usa en el día a día.",
  "**Personas**: grupos DevOps, Desarrollo y Soporte con MFA obligatorio y credenciales temporales; cada grupo con lo mínimo que necesita (AWS, 2024b). En la demo se usó un usuario con permisos de administrador por tiempo limitado; en producción se reemplaza por roles acotados.",
  "**Rol de instancia** (mínimo privilegio, sin llaves en el código, `iam.tf`): leer solo sus dos secretos en Secrets Manager, leer, escribir y borrar en `s3://<bucket>/logos/*` y listar ese bucket, descargar la imagen de su repositorio de ECR, escribir en su grupo de CloudWatch Logs y la política administrada de Systems Manager para Session Manager. Los metadatos de la instancia exigen IMDSv2.",
  "**Auditoría**: CloudTrail en todas las regiones, con los registros en un bucket aparte.",
]);
H2("6.3 Autenticación y autorización de la aplicación");
P("La autenticación es propia y está en el código de la API (`app/core/security.py`, `app/services/auth.py`, `app/web/session.py`). Sigue las recomendaciones de OWASP para gestión de sesiones y control de acceso, que es la primera categoría de riesgo en el OWASP Top 10:2025 (OWASP Foundation, 2025a, 2025b):");
B([
  "**Contraseñas** con argon2 (librería pwdlib), mínimo 8 caracteres. Si el correo no existe se verifica contra un hash ficticio para que la respuesta tarde lo mismo y no revele qué cuentas existen.",
  "**Token de acceso**: JWT firmado (HS256) con vigencia de **15 minutos**; lleva el usuario, el tipo de token (`access`), el gimnasio y el rol. La clave `GV_SECRET_KEY` viene de Secrets Manager y la API no arranca en producción si tiene menos de 32 caracteres.",
  "**Refresh token** opaco de 48 bytes aleatorios, válido 30 días. En la base solo se guarda su hash SHA-256. Cada uso lo **rota** (sirve una sola vez) y, si reaparece uno ya usado, se interpreta como robo y se **revocan todas las sesiones** del usuario. El cierre de sesión lo revoca.",
  "**Panel web**: cookie `gv_session` HttpOnly, SameSite=Lax y Secure en producción, limitada a `/panel` y con 8 horas de vida; los formularios usan **CSRF de doble envío** (cookie `gv_csrf` comparada en tiempo constante con el campo del formulario). Solo entran entrenadores y administradores.",
  "**En el teléfono**, los tokens se cifran con AES-GCM usando una clave guardada en el **Android Keystore**.",
  "**Autorización**: cada ruta declara `require_role(...)` y responde 401 sin sesión válida y 403 sin el rol adecuado.",
]);
P("Amazon Cognito (MFA, federación con Google, recuperación de contraseña gestionada) queda como **evolución futura**: hoy no hace falta para 6.000 socios y su adopción exigiría migrar cuentas existentes.");
H2("6.4 Aislamiento entre gimnasios (multi-tenant)");
P("Todas las tablas de negocio llevan `gym_id`. Los servicios reciben el gimnasio del **usuario autenticado** y nunca del cliente, y cada consulta filtra por él; un recurso de otro gimnasio responde como si no existiera. Las pruebas automáticas lo verifican con dos gimnasios de ejemplo: `test_role_guard_and_gym_isolation` comprueba que cada miembro del personal ve solo su gimnasio, `test_panel_cannot_touch_another_gym` intenta modificar planes y ejercicios ajenos desde el panel y `test_overview_of_the_gym` confirma que las estadísticas no mezclan datos (unos 100 tests en total corren con `pytest`). Los logos se guardan en S3 con el prefijo del gimnasio. Row-Level Security de PostgreSQL queda como **evolución**: sería una segunda barrera aunque el código tuviera un error.");
H2("6.5 Seguridad de red");
T("Grupos de seguridad (reglas de entrada).", ["Grupo", "Permite entrada desde", "Puerto"], [
  ["sg-alb", "Lista de prefijos administrada de CloudFront (`com.amazonaws.global.cloudfront.origin-facing`)", "TCP 443 en producción (80 en la demo)"],
  ["sg-api", "Solo sg-alb", "TCP 8000"],
  ["sg-rds", "Solo sg-api", "TCP 5432"],
], [14, 60, 26]);
B([
  "Las referencias entre grupos, en lugar de rangos de IP, hacen que la regla siga valiendo aunque las instancias cambien de dirección (AWS, s.f.-a).",
  "**Sin SSH**: no hay puerto 22 ni llaves; el equipo entra a las instancias con Systems Manager Session Manager, que deja registro.",
  "**Cabecera secreta CloudFront → ALB**: el ALB reenvía solo si la petición trae la cabecera con el valor secreto; si no, responde 403. Junto con la lista de prefijos, impide saltarse CloudFront y el WAF (AWS, s.f.-e).",
  "**AWS WAF** con reglas gestionadas (conjunto común, entradas maliciosas conocidas, IP de mala reputación) y un límite de 1.000 peticiones cada 5 minutos por IP. En la demo se activa con la variable `enable_waf`.",
]);
H2("6.6 Cifrado, secretos y cumplimiento legal");
B([
  "**En tránsito**: HTTPS con TLS 1.2 o superior en CloudFront; en producción también CloudFront → ALB con un certificado de ACM para `api.gymvisual.co`. En la demo, sin dominio propio, ese tramo va por HTTP dentro de la red de AWS con la cabecera secreta. La API se conecta a RDS con TLS, que la base exige (`rds.force_ssl = 1`).",
  "**En reposo**: RDS, sus snapshots y los volúmenes EBS cifrados con llaves de AWS KMS; S3 con cifrado del lado del servidor (SSE-S3 en la demo, llave propia de KMS en producción) y bloqueo de todo acceso público.",
  "**Secretos**: la contraseña maestra de RDS la gestiona RDS en Secrets Manager (con rotación automática) y la clave de firma de los JWT está en otro secreto; ninguno está en el repositorio.",
  "**Ley 1581 de 2012**: el gimnasio es el responsable del tratamiento y GYMVISUAL el encargado. La app pide la autorización del socio al registrarse, se publica la política de tratamiento y se atienden los derechos de conocer, actualizar, rectificar y suprimir (Congreso de la República de Colombia, 2012). Los datos se alojan en Estados Unidos, país incluido por la SIC entre los que tienen un nivel adecuado de protección (Superintendencia de Industria y Comercio [SIC], 2017); el contrato con cada gimnasio lo debe recoger.",
]);
H2("6.7 Matriz de control de acceso (RBAC)");
T("Permisos por rol. Los tres primeros roles son los reales de la aplicación; los dos últimos son del equipo de GYMVISUAL.", ["Rol", "Perfil y socios", "Ejercicios y planes", "Sesiones y series", "Resumen, avisos y marca", "Infraestructura AWS"], [
  ["socio", "Ver y editar el propio", "Ver su plan vigente", "Registrar y sincronizar las propias; ver su progreso", "Sin acceso", "Sin acceso"],
  ["entrenador", "Ver los socios de su gimnasio; asignar planes", "Crear, editar y borrar en su gimnasio", "Ver adherencia y última sesión de sus socios", "Sin acceso", "Sin acceso"],
  ["admin", "Gestión completa en su gimnasio", "Igual que el entrenador", "Ver todas las de su gimnasio", "Ver resumen, enviar avisos, cambiar nombre, logo y color", "Sin acceso"],
  ["Soporte GYMVISUAL", "Solo con autorización del gimnasio", "Lectura", "Lectura", "Lectura", "Leer logs en CloudWatch"],
  ["DevOps GYMVISUAL", "Sin acceso a datos personales", "Sin acceso", "Sin acceso", "Sin acceso", "Administrar con MFA y roles temporales"],
], [14, 19, 17, 19, 17, 14]);

// ---------------------------------------------------------------- 7. Alta disponibilidad
H1("7. Alta disponibilidad y tolerancia a fallos");
H2("7.1 Mecanismos diseñados");
T("Mecanismos y la falla que cubre cada uno.", ["Mecanismo", "Falla que cubre", "Cómo funciona"], [
  ["Offline-first (Room + sync idempotente)", "Sin Internet en el gimnasio o backend caído", "Cada serie se guarda en el teléfono con un UUID del cliente; `POST /api/v1/sync` hace upsert por UUID, así reenviar no duplica. La app envía lo pendiente al abrir la pantalla Hoy y WorkManager reintenta cada hora"],
  ["Dos zonas de disponibilidad", "Caída de un centro de datos", "Instancias, nodos del ALB y base repartidos en us-east-1a y 1b"],
  ["Health checks del ALB", "Instancia colgada", "Consulta `/api/v1/health` (que también prueba la base) cada 10 s; tras 3 fallos deja de enviarle tráfico (AWS, s.f.-b)"],
  ["Auto Scaling Group (mín. 2)", "Instancia caída o pico", "Usa el health check del ALB, reemplaza la instancia enferma y escala para mantener la CPU en 60 %; las imágenes nuevas se despliegan reemplazando nodos de uno en uno"],
  ["RDS Multi-AZ", "Falla de la base primaria o de su zona", "Réplica síncrona en otra zona; la standby asume en 1–2 min con el mismo endpoint (AWS, s.f.-d)"],
  ["Backups automáticos y PITR", "Borrado accidental o datos corruptos", "Retención de 7 días en producción (1 en la demo); restauración a cualquier segundo dentro de la ventana"],
  ["Copia de snapshots a us-east-2 + Terraform", "Desastre en toda la región", "Snapshot diario copiado a otra región; la infraestructura se recrea con el mismo código"],
  ["Versionado de S3", "Logo o archivo borrado", "Se recupera la versión anterior"],
], [24, 24, 52]);
H2("7.2 Disponibilidad objetivo");
P("Disponibilidad = (tiempo total − tiempo caído) ÷ tiempo total. Con un objetivo de **99,9 %** mensual, el tiempo caído máximo es (1 − 0,999) × 30,4 días × 24 h × 60 min ≈ **43,8 minutos al mes**. Para el socio, la disponibilidad percibida al registrar un entrenamiento es aún mayor, porque esa función no depende del servidor: una caída retrasa la sincronización, no el entrenamiento.");
H2("7.3 RTO (tiempo máximo de recuperación)");
P("RTO = T~detección~ + T~notificación~ + T~restauración~ + T~verificación~.");
T("RTO por escenario.", ["Escenario", "Detección", "Notificación", "Restauración", "Verificación", "RTO"], [
  ["A. Cae una instancia EC2", "30 s (3 × 10 s)", "Automática", "0 s: el ALB envía a la otra; el ASG repone en ~5 min en segundo plano", "Automática", "≈ 30 s"],
  ["B. Cae una zona (con la base primaria)", "1 min", "Evento de RDS → SNS", "1–2 min de failover Multi-AZ; el ALB deja la zona", "2 min", "≈ 5 min"],
  ["C. Error humano o datos corruptos", "5 min (alarma)", "2 min (SNS)", "30 min (restauración PITR)", "15 min", "≈ 52 min (objetivo ≤ 2 h)"],
  ["D. Desastre regional", "5 min", "2 min", "1 h 30 min (`terraform apply` en us-east-2 desde el snapshot copiado)", "30 min", "≈ 2 h 7 min (objetivo ≤ 4 h)"],
  ["E. Sin Internet en el gimnasio", "Inmediata (en el teléfono)", "No aplica", "No aplica: se sigue entrenando", "Al volver la red", "0 para el registro"],
], [22, 13, 13, 28, 11, 13]);
H2("7.4 RPO (pérdida máxima de datos)");
P("RPO = ΔT~entre copias~ + T~latencia de sincronización~.");
T("RPO por escenario.", ["Escenario", "Mecanismo", "RPO"], [
  ["A / B. Instancia, base o zona", "Réplica síncrona Multi-AZ: cada transacción se confirma en las dos zonas", "≈ 0"],
  ["C. Error humano o datos corruptos", "PITR con los registros de transacciones que RDS sube cada 5 minutos", "≤ 5 min"],
  ["D. Desastre regional", "Snapshot diario copiado a us-east-2", "≤ 24 h (minutos si se activa la réplica de backups entre regiones)"],
  ["Servidor caído o sin red", "La serie ya está en Room; se reenvía con el mismo UUID", "0: nada se pierde ni se duplica"],
  ["Pérdida del teléfono antes de sincronizar", "Envío al abrir la app y WorkManager cada hora con red", "Lo no enviado: normalmente nada; como máximo ~1 h con conexión"],
], [30, 46, 24]);
P("En la demo la base está en una sola zona para ahorrar; ahí el escenario B se resuelve restaurando el último backup (RTO de decenas de minutos, RPO ≤ 5 min). Activar `multi_az = true` lleva la demo al diseño de producción sin otros cambios.");

// ---------------------------------------------------------------- 8. Observabilidad y FinOps
H1("8. Observabilidad y FinOps");
H2("8.1 Métricas, logs y health checks");
T("Qué se mide y para qué.", ["Fuente", "Métricas o registros", "Para qué"], [
  ["ALB", "RequestCount, HTTPCode_Target_5XX_Count, TargetResponseTime, UnHealthyHostCount", "Errores, latencia y nodos fuera de servicio"],
  ["EC2 / ASG", "CPUUtilization, número de instancias en servicio", "Escalamiento y rightsizing"],
  ["RDS", "CPUUtilization, FreeStorageSpace, DatabaseConnections, ReadLatency/WriteLatency", "Saturación y espacio de la base"],
  ["API", "Logs de acceso de uvicorn y errores, enviados con el driver `awslogs` a CloudWatch Logs", "Diagnóstico centralizado sin entrar a las instancias"],
  ["Health check", "`GET /api/v1/health` → `status`, `database` (ejecuta `SELECT 1`), instancia y zona", "El ALB decide a qué nodo enviar; demuestra qué zona responde"],
], [14, 50, 36]);
P("Los logs de todas las instancias llegan a un mismo grupo de CloudWatch Logs, con un stream por instancia y retención limitada (7 días en la demo, 30 en producción), así que una instancia reemplazada no se lleva sus registros. Un dashboard reúne peticiones, errores 5xx, latencia media y p95, nodos sanos, CPU de la API y CPU y conexiones de la base.");
H2("8.2 Alarmas");
T("Alarmas de CloudWatch definidas en `observability.tf`; todas notifican al tema de SNS, también al volver a OK (AWS, s.f.-g).", ["Alarma", "Condición", "Acción esperada"], [
  ["5xx de la API", "HTTPCode_Target_5XX_Count ≥ 5 en 5 minutos", "Revisar logs de la API y el último despliegue"],
  ["5xx del balanceador", "HTTPCode_ELB_5XX_Count ≥ 5 en 5 minutos (502/503/504)", "No hay nodos sanos o se cayeron: ver el target group"],
  ["Nodos no sanos", "UnHealthyHostCount > 0 durante 3 minutos", "Ver por qué falla el health check; el ASG ya está reemplazando"],
  ["CPU de RDS", "Más de 80 % durante 10 minutos", "Revisar consultas; valorar subir de clase o añadir réplica"],
  ["CPU del ASG", "Más de 80 % durante 10 minutos", "La política de escalado apunta a 60 %: confirmar que escala y revisar el máximo"],
], [20, 42, 38]);
H2("8.3 FinOps: control de costos");
P("Se siguen las fases del FinOps Framework (FinOps Foundation, 2025): **informar** (saber quién gasta qué), **optimizar** y **operar** con decisiones compartidas entre ingeniería y negocio (Storment y Fuller, 2023).");
B([
  "**Etiquetas**: el proveedor de Terraform aplica por defecto `Project=gymvisual` y `Env=demo|prod` a todo recurso, y Cost Explorer se filtra por ellas (`aws ce get-cost-and-usage` con filtro por etiqueta).",
  "**AWS Budgets**: presupuesto de US$15 en la demo, filtrado por `Project=gymvisual`, con alertas al 50 % y al 100 % del gasto real y al 100 % del pronóstico; en producción, US$220 al mes con alerta al 80 % y otra por pronóstico. Las alertas pueden llegar con horas de retraso, por eso se complementan con la revisión diaria (AWS, s.f.-c).",
  "**Rightsizing**: t3.micro en la demo y t3.small en producción; tras dos semanas de métricas se revisan las recomendaciones de Compute Optimizer.",
  "**Compromisos**: un Compute Savings Plan y una instancia reservada de RDS a un año ahorran cerca del 30 % de la parte de cómputo (unos US$24 de US$80 al mes); se contratan cuando la carga base sea estable.",
  "**Red**: el endpoint gateway de S3 es gratis y evita los US$0,045 por GB del NAT; un NAT por zona costaría unos US$36 más al mes y se decide con datos de uso.",
  "**Apagar lo que no se usa**: la demo se destruye con `terraform destroy` al terminar las pruebas y se comprueba con la API de etiquetas que no queda nada facturando.",
  "**Métrica unitaria**: costo de infraestructura por socio activo (≈ US$0,032) y por gimnasio (≈ US$7,60 al mes, frente a un ingreso medio de unos US$62).",
]);

// ---------------------------------------------------------------- 9. IaC
H1("9. Infraestructura como código (IaC)");
H2("9.1 Componentes candidatos");
T("Qué se automatiza con Terraform y qué no.", ["Componente", "¿IaC?", "Por qué"], [
  ["VPC, subredes, tablas de rutas, IGW, NAT, endpoint S3", "Sí", "Se repiten igual en cada entorno y región; un CIDR mal escrito rompe todo"],
  ["Grupos de seguridad", "Sí", "La regla queda revisable en el código y en el `plan` antes de aplicarse"],
  ["Roles y políticas IAM", "Sí", "El mínimo privilegio se documenta y versiona"],
  ["RDS (subnet group, instancia, parámetros)", "Sí", "Misma configuración en demo, producción y recuperación regional"],
  ["ALB, target group, listeners y regla de la cabecera", "Sí", "Dependen de la red y del ASG; Terraform resuelve el orden"],
  ["Plantilla de lanzamiento y Auto Scaling Group", "Sí", "El ~user data~ fija cómo arranca cada nodo"],
  ["CloudFront, WAF, ECR, S3", "Sí", "Infraestructura estable con muchas opciones"],
  ["CloudWatch (logs, alarmas, dashboard), SNS, Budgets", "Sí", "La observabilidad y el control de costos nacen con el entorno"],
  ["Imagen Docker de la API", "No", "Es un artefacto de la aplicación: se construye con `docker build` y Terraform solo usa su etiqueta"],
  ["Migraciones de esquema y datos de ejemplo", "No", "Son de la aplicación (Alembic al arrancar) y de operación (seed por SSM)"],
  ["Confirmación del correo de SNS", "Parcial", "Terraform crea la suscripción; el destinatario debe aceptarla"],
  ["Cuenta, raíz con MFA, facturación", "No", "Se hacen una vez y a mano, con la cuenta raíz"],
  ["Estado de Terraform", "Sí en producción", "Local en la demo; en producción, backend S3 con bloqueo y cifrado"],
], [36, 12, 52]);
H2("9.2 Herramienta: Terraform frente a CloudFormation");
T("Comparación de herramientas.", ["Criterio", "Terraform", "AWS CloudFormation"], [
  ["Lenguaje", "HCL, con variables, bucles y módulos", "YAML o JSON"],
  ["Vista previa", "`terraform plan` muestra cada cambio", "Change sets"],
  ["Estado", "Archivo de estado que hay que guardar y bloquear", "Lo gestiona AWS"],
  ["Proveedores", "AWS y muchos más (DNS externo, GitHub, Cloudflare)", "Solo AWS (y extensiones)"],
  ["Destrucción", "`terraform destroy` borra todo lo creado", "Borrar el stack"],
], [22, 40, 38]);
P("Se elige **Terraform**: el `plan` legible facilita revisar los cambios en equipo, el mismo lenguaje sirve si se añaden proveedores fuera de AWS y `destroy` encaja con la disciplina de apagar la demo (HashiCorp, s.f.; Brikman, 2022). El costo es gestionar el estado: en la demo queda local e ignorado por git; en producción irá en S3 con bloqueo.");
H2("9.3 Pseudocódigo demostrativo");
CODE([
  "entrada: region, zonas = [a, b], tipo_instancia, multi_az, correo_alarmas, enable_waf",
  "etiquetas por defecto: Project=gymvisual, Env=demo",
  "crear VPC 10.0.0.0/16 con Internet Gateway",
  "para i, zona en zonas:",
  "    subred pública      10.0.(i+1).0/24   ruta 0.0.0.0/0 -> IGW",
  "    subred aplicación   10.0.(i+11).0/24  ruta 0.0.0.0/0 -> NAT",
  "    subred datos        10.0.(i+21).0/24  sin ruta a Internet",
  "crear NAT en la subred pública de la zona a; endpoint gateway de S3",
  "sg_alb: entrada 80/443 desde la lista de prefijos de CloudFront",
  "sg_api: entrada 8000 solo desde sg_alb",
  "sg_rds: entrada 5432 solo desde sg_api",
  "rds = postgres 16 en subredes de datos, sg_rds, cifrado KMS, contraseña gestionada en Secrets Manager",
  "rol_instancia = {leer 2 secretos, s3:logos/*, ECR pull, SSM, CloudWatch Logs}",
  "plantilla = Amazon Linux 2023 + user_data(",
  "    leer secretos; docker login ECR; docker run imagen -p 8000 con GV_DATABASE_URL, GV_AZ, GV_INSTANCE_ID)",
  "asg = plantilla en subredes de aplicación a y b, min 2, max 4, health check del ALB",
  "alb en subredes públicas; target group HTTP 8000, health /api/v1/health",
  "listener: si cabecera secreta correcta -> reenviar al target group; si no -> 403",
  "cloudfront: origen = alb, añade cabecera secreta, HTTPS al cliente; waf si enable_waf",
  "alarmas (5xx, hosts no sanos, CPU RDS, CPU ASG) -> SNS(correo); presupuesto 15 USD",
  "salidas: url de CloudFront, endpoint de RDS, nombre del ASG",
]);
H2("9.4 Fragmentos del código real");
P("El código completo está en `infra/terraform/` (anexo B). Estos fragmentos muestran las piezas que sostienen la comunicación entre nodos y la seguridad:");
P("Regla de sg-rds: la base solo acepta 5432 desde el grupo de la API, sin rangos de IP.");
fragmento("security.tf", 'resource "aws_vpc_security_group_ingress_rule" "rds_from_api"', 12);
P("Regla del listener: solo pasa al target group lo que trae la cabecera que añade CloudFront; el resto recibe 403.");
fragmento("alb.tf", 'resource "aws_lb_listener_rule" "from_cloudfront"', 20);
P("El Auto Scaling Group (`compute.tf`) usa las dos subredes de aplicación, `health_check_type = \"ELB\"` y reemplazo gradual de nodos (`instance_refresh`); la base (`rds.tf`) usa `manage_master_user_password`, `storage_encrypted` y `multi_az = var.db_multi_az`. Ambos bloques completos están en el anexo B.");
H2("9.5 Flujo de despliegue");
P("`infra/deploy.sh` encadena los pasos: (1) `terraform apply` del repositorio ECR; (2) `docker build` y `docker push` de la imagen de la API; (3) `terraform apply` completo; (4) carga de datos de ejemplo con un comando de SSM; (5) pruebas y evidencias y, al terminar, `terraform destroy`. El correo de las alarmas se pasa como variable y no se guarda en el repositorio.");

// ---------------------------------------------------------------- 10. Conclusiones
H1("10. Conclusiones y reflexión integradora");
H2("10.1 Trade-offs asumidos");
B([
  "**Disponibilidad frente a costo**: RDS Multi-AZ y la red privada con NAT son el 58 % de la factura. Se aceptan porque el negocio promete no perder el historial de los socios; la demo los reduce para no pagar lo que no se evalúa.",
  "**EC2 con Auto Scaling frente a Beanstalk o contenedores gestionados**: mismo costo y más control a cambio de mantener la imagen del sistema operativo. ECS con Fargate quitaría esa tarea a cambio de un costo por vCPU algo mayor.",
  "**Autenticación propia frente a Cognito**: ya funciona, tiene pruebas y no ata a un proveedor, pero no ofrece MFA ni federación todavía.",
  "**Aislamiento en el código frente a RLS**: más simple de operar, pero depende de que cada consulta filtre por `gym_id`; las pruebas mitigan el riesgo, no lo eliminan.",
  "**Una región**: us-east-1 es la más barata; el desastre regional se cubre con copias y con Terraform, aceptando un RTO de horas.",
  "**Offline-first**: añade complejidad (UUID del cliente, upsert idempotente), pero es lo que hace tolerable cualquier caída para el socio.",
]);
H2("10.2 Riesgos residuales");
T("Riesgos que quedan y su mitigación prevista.", ["Riesgo", "Impacto", "Mitigación"], [
  ["Un solo NAT Gateway (zona a)", "Si cae la zona a, las instancias de b no descargan imágenes ni leen secretos al arrancar", "Un NAT por zona o endpoints de interfaz para ECR, SSM y Secrets Manager"],
  ["Sin MFA para el personal del gimnasio", "Una contraseña robada da acceso al panel", "TOTP en el panel o migración a Cognito"],
  ["Aislamiento solo en la aplicación", "Un error en una consulta podría exponer datos de otro gimnasio", "Row-Level Security y revisión de seguridad en cada cambio"],
  ["Clave JWT única (HS256)", "Rotarla cierra todas las sesiones", "Rotación planificada; claves asimétricas con identificador de clave"],
  ["Tramo CloudFront → ALB por HTTP en la demo", "Tráfico sin cifrar dentro de AWS", "Dominio propio con certificado de ACM en producción"],
  ["Estado de Terraform local", "Pérdida o conflicto entre miembros", "Backend S3 con bloqueo antes de producción"],
], [26, 37, 37]);
H2("10.3 Evolución futura y reflexión");
P("Los siguientes pasos son, en orden: integración continua con GitHub Actions y credenciales OIDC para desplegar sin llaves; NAT por zona o endpoints de interfaz; Cognito con MFA para el personal; Row-Level Security; réplica de lectura y réplica de backups entre regiones cuando se acerquen los 30.000 socios; y Savings Plans cuando la carga base se estabilice.");
P("El proyecto mostró que las decisiones de infraestructura salen del modelo de negocio: el precio en pesos obliga a vigilar cada dólar (FinOps), la promesa de no perder entrenamientos justifica Multi-AZ y el diseño offline-first, y vender a muchos gimnasios con una sola base convierte el aislamiento entre clientes en el requisito de seguridad central. Escribir la infraestructura como código obligó a precisar lo que en el segundo corte eran solo cajas en un diagrama (puertos, rutas, permisos) y permitió levantarla, probarla y destruirla en horas.");

// ---------------------------------------------------------------- 11. Informe de despliegue
H1("11. Informe de despliegue en AWS");
H2("11.1 Objetivo y requisitos");
T("Requisitos mínimos del despliegue y cómo se cumplen.", ["Requisito", "Cómo se cumple", "Evidencia"], [
  ["Mínimo 3 nodos", "4 nodos: ALB, 2 EC2 t3.micro (una por zona) y RDS PostgreSQL 16", "E2, E3, E5"],
  ["2 servicios comunicándose", "API FastAPI → PostgreSQL; además ALB → réplicas de la API", "E4, E7, E8"],
  ["Comunicación documentada", "Sección 11.3: protocolos, puertos, grupos de seguridad y rutas", "E6"],
  ["Conexión entre zonas o subredes", "La EC2 de us-east-1b (10.0.12.0/24) consulta RDS en us-east-1a (10.0.21.0/24)", "E8"],
  ["Evidencia funcional", "Respuestas de `/api/v1/health` alternando zonas, logs y la app Android sincronizando", "E7, E9, E11"],
  ["Desplegado con IaC", "Terraform en `infra/terraform/`", "E1, E13"],
], [24, 58, 18]);
H2("11.2 Arquitectura desplegada");
P("La figura 5 muestra lo desplegado: la red de seis subredes con un NAT y el endpoint de S3, el ALB con su target group en el puerto 8000, el Auto Scaling Group de t3.micro con Amazon Linux 2023 y Docker, RDS PostgreSQL 16 db.t3.micro, ECR, el bucket de logos, dos secretos, CloudFront, cinco alarmas con su dashboard, SNS y el presupuesto. Cada nodo lee sus secretos con el rol de la instancia, descarga la imagen y arranca el contenedor; las migraciones toman un bloqueo de PostgreSQL para que solo un nodo las aplique.");
H2("11.3 Comunicación entre servicios");
T("Protocolos, puertos y reglas que permiten cada flujo.", ["Origen → destino", "Protocolo / puerto", "Regla que lo permite", "Subredes y zonas"], [
  ["Cliente → CloudFront", "HTTPS / 443", "Público", "Internet"],
  ["CloudFront → ALB", "HTTP / 80 + cabecera secreta", "sg-alb: prefijos de CloudFront; regla del listener", "Internet → públicas 10.0.1.0/24 y 10.0.2.0/24"],
  ["ALB → API", "HTTP / 8000", "sg-api: solo desde sg-alb", "Públicas → aplicación 10.0.11.0/24 y 10.0.12.0/24"],
  ["ALB → API (health check)", "HTTP / 8000 `GET /api/v1/health`", "sg-api: solo desde sg-alb", "Ambas zonas"],
  ["API → RDS", "PostgreSQL / 5432 con TLS", "sg-rds: solo desde sg-api", "Aplicación 1a y **1b → datos 1a (entre zonas)**"],
  ["API → ECR, Secrets Manager, SSM, CloudWatch", "HTTPS / 443", "Salida de sg-api; ruta 0.0.0.0/0 al NAT", "Aplicación → pública 1a → Internet"],
  ["API → S3", "HTTPS / 443", "Salida de sg-api; ruta al endpoint gateway", "Aplicación → S3 sin NAT"],
  ["Operador → instancia", "Session Manager (HTTPS saliente del agente)", "Sin regla de entrada; IAM", "Ninguna entrada abierta"],
], [22, 22, 30, 26]);
H2("11.4 Procedimiento");
CODE([
  "aws login --profile gymvisual && export AWS_PROFILE=gymvisual   # sesión temporal, sin llaves",
  "bash infra/deploy.sh                # ECR, imagen Docker, terraform apply, espera 2 nodos sanos",
  "bash infra/seed.sh                  # datos de ejemplo por SSM (sin SSH)",
  "python infra/prueba_funcional.py https://<id>.cloudfront.net logo.png",
  "bash infra/evidencias.sh            # salidas de la CLI en infra/evidencias/",
  "terraform -chdir=infra/terraform destroy -var image_tag=<tag>",
]);
H2("11.5 Evidencias");
P("Aquí van las evidencias de la comunicación entre nodos (E7, E8 y E11). Las capturas que confirman que cada recurso existe están en el anexo C para no alargar el informe: E1 `terraform apply` y sus salidas, E2 VPC y subredes, E3 instancias en dos zonas, E4 target group sano, E5 RDS, E6 grupos de seguridad, E9 logs, E10 alarmas y dashboard, E12 costo y E13 `terraform destroy`.");
EVS.forEach((e, i) => { if (e.inline) EVIDENCIA(e.t, e.f, i + 1, 6.0, 190); });
H2("11.6 Resultados de la validación");
P("Criterios de aceptación: (1) las respuestas de `/api/v1/health` por CloudFront son HTTP 200 y se reparten entre las dos zonas; (2) el nodo de la zona b llega a RDS y la IP de destino pertenece a 10.0.21.0/24, lo que prueba el tráfico entre zonas permitido solo por sg-rds; (3) el ALB no es alcanzable sin pasar por CloudFront; (4) la API y la app funcionan de punta a punta contra la base desplegada. El despliegue final se hizo el 29 de noviembre de 2026 en la cuenta del equipo (690998797518, us-east-1).");
T("Resultados observados.", ["Prueba", "Resultado", "Evidencia"], [
  ["20 peticiones a `/api/v1/health` por CloudFront", "20/20 con HTTP 200 y `database: ok`; 11 atendidas por el nodo de us-east-1a y 9 por el de us-east-1b", "E7"],
  ["Nodo de la zona b → RDS en la zona a", "Por SSM, el contenedor del nodo 10.0.12.64 (us-east-1b) abre TCP 5432 contra 10.0.21.103 (subred de datos de us-east-1a); el nodo de la zona a llega a la misma IP", "E8"],
  ["Logos en S3 desde los dos nodos", "El logo subido desde el panel (4.729 bytes) se sirve con HTTP 200 desde ambos nodos, leído de S3 por el endpoint gateway", "E8"],
  ["Acceso directo al DNS del ALB", "No conecta (tiempo de espera agotado): sg-alb solo admite la lista de prefijos de CloudFront, así que el bloqueo ocurre en la red, antes incluso de la regla del listener que responde 403", "E7"],
  ["API de punta a punta", "Login del socio (JWT de 15 min), `GET /me/plan`, dos `POST /sync` con el mismo lote (1 sesión y 3 series aceptadas, 0 rechazadas, sin duplicar) y lecturas de `/me/today` desde ambos nodos con el mismo resultado", "E8"],
  ["App Android firmada contra CloudFront", "Inicia sesión por HTTPS, descarga el plan desde RDS, muestra la marca del gimnasio y queda «Al día» con la sesión sincronizada", "E11"],
  ["Observabilidad", "Las 5 alarmas pasan a OK y notifican por SNS al correo suscrito; los logs de ambos contenedores llegan a /gymvisual/api", "E9, E10"],
], [26, 58, 16]);
P("Problemas encontrados: (1) en una cuenta sin uso previo de Auto Scaling, el primer `apply` falla con «Access denied … AWSServiceRoleForAutoScaling» porque el rol de servicio se crea en ese momento y aún no se ha propagado; `deploy.sh` ahora lo crea antes y espera 20 s. (2) Un primer ensayo se desplegó por error en otra cuenta (773138022841) configurada en la AWS CLI; se destruyó y se repitió en la cuenta del equipo iniciando sesión con `aws login`, sin crear llaves de acceso permanentes. (3) En la demo, la sesión de la CLI fue la del usuario raíz; en producción se usaría un rol de despliegue con permisos mínimos y MFA (capítulo 6).");
H2("11.7 Costos de la prueba");
T("Costo estimado por hora de la demo (precios bajo demanda de us-east-1).", ["Recurso", "Cálculo", "USD/hora"], [
  ["Application Load Balancer", "US$0,0225/h + LCU mínimas", "0,023"],
  ["NAT Gateway", "US$0,045/h (+ US$0,045/GB procesado)", "0,045"],
  ["2 × EC2 t3.micro", "2 × US$0,0104/h", "0,021"],
  ["RDS db.t3.micro Single-AZ", "US$0,018/h", "0,018"],
  ["IPv4 públicas (2 del ALB y 1 del NAT)", "3 × US$0,005/h", "0,015"],
  ["Almacenamiento (EBS, RDS 20 GB), secretos, logs", "Prorrateado", "≈ 0,010"],
  ["**Total**", "≈ US$3,1 por día; menos de US$7 en 48 horas", "**≈ 0,13**"],
], [36, 46, 18], { right: [2], totalRows: [6] });
T("Costo de la prueba según las horas encendida (evidencia E12).", ["Despliegue", "Horas", "USD"], [
  ["Ensayo en la otra cuenta (29-nov, 02:20 a 20:15 UTC)", "17,9", "2,41"],
  ["Despliegue final en la cuenta del equipo (29-nov, 20:31 a 21:15 UTC)", "0,75", "0,10"],
  ["**Total**", "18,7", "**2,51**"],
], [60, 20, 20], { right: [1, 2], totalRows: [2] });
P("Con el detalle por recurso, la arquitectura desplegada cuesta US$0,1345 por hora; lo más caro es el NAT Gateway (33 %), seguido del ALB y las IPv4 públicas. CloudFront, S3, ECR, Session Manager y AWS Budgets quedaron en su nivel gratuito o por debajo de un centavo. En la cuenta del equipo el cargo se descuenta de los créditos del plan gratuito. Cost Explorer publica el costo con hasta 24 horas de retraso, por eso la consulta por la etiqueta `Project=gymvisual` hecha durante la prueba aún mostraba US$0,00; el valor de la tabla se calculó con los precios bajo demanda y las horas reales, y la diferencia esperada es de centavos (tráfico y LCU). Al terminar, `terraform destroy` eliminó los 68 recursos y una comprobación posterior confirmó 0 instancias, NAT, balanceadores, bases RDS, IP elásticas, distribuciones de CloudFront y repositorios ECR (E13).");

// ---------------------------------------------------------------- Declaración de IA
H1("Declaración del uso de inteligencia artificial");
P("En este proyecto se usó **Claude (Anthropic)** como asistente de programación y redacción, con este alcance:");
B([
  "**Código de la aplicación**: generación y revisión de partes del backend (FastAPI), del panel y de la app Android, y de sus pruebas automáticas.",
  "**Infraestructura como código**: borrador de los archivos de Terraform y del script de despliegue.",
  "**Documento**: borradores de redacción a partir del documento del segundo corte, cálculo de tablas de costos, RTO y RPO, búsqueda y verificación de referencias.",
  "**Diagramas**: dibujo de los diagramas en SVG a partir de la arquitectura definida por el equipo.",
]);
P("El equipo definió el modelo de negocio, las decisiones de arquitectura y los criterios de aceptación; revisó, corrigió y probó todo lo generado (las pruebas automáticas y el despliegue real se ejecutaron y verificaron), y es responsable del contenido final.");
MARCADOR("REVISIÓN PERSONAL: cada integrante describe aquí, en uno o dos párrafos, qué revisó o cambió de lo generado con IA y qué aprendió (Edwyn Stiven Posada Casadiego, David Cano Martínez, Nicolás Ríos Contreras)");

// ---------------------------------------------------------------- 12. Referencias
H1("12. Referencias");
const refs = [
  "Amazon Web Services. (2024a). ~AWS Well-Architected Framework: Reliability pillar~. https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/welcome.html",
  "Amazon Web Services. (2024b). ~AWS Well-Architected Framework: Security pillar~. https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/welcome.html",
  "Amazon Web Services. (s.f.-a). Control traffic to your AWS resources using security groups. En ~Amazon VPC user guide~. https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html",
  "Amazon Web Services. (s.f.-b). Health checks for Application Load Balancer target groups. En ~Elastic Load Balancing: Application Load Balancers~. https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html",
  "Amazon Web Services. (s.f.-c). Managing your costs with AWS Budgets. En ~AWS Cost Management user guide~. https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html",
  "Amazon Web Services. (s.f.-d). Multi-AZ DB instance deployments for Amazon RDS. En ~Amazon RDS user guide~. https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZSingleStandby.html",
  "Amazon Web Services. (s.f.-e). Restrict access to Application Load Balancers. En ~Amazon CloudFront developer guide~. https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/restrict-access-to-load-balancer.html",
  "Amazon Web Services. (s.f.-f). ~Shared responsibility model~. https://aws.amazon.com/compliance/shared-responsibility-model/",
  "Amazon Web Services. (s.f.-g). Using Amazon CloudWatch alarms. En ~Amazon CloudWatch user guide~. https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/AlarmThatSendsEmail.html",
  "Brikman, Y. (2022). ~Terraform: Up & running~ (3.ª ed.). O'Reilly Media.",
  "Congreso de la República de Colombia. (2012, 17 de octubre). ~Ley Estatutaria 1581 de 2012, por la cual se dictan disposiciones generales para la protección de datos personales~. Diario Oficial 48587. https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=49981",
  "FinOps Foundation. (2025). ~FinOps Framework 2025~. https://www.finops.org/framework/",
  "HashiCorp. (s.f.). ~AWS provider documentation~. Terraform Registry. https://registry.terraform.io/providers/hashicorp/aws/latest/docs",
  "Mell, P., y Grance, T. (2011). ~The NIST definition of cloud computing~ (NIST Special Publication 800-145). National Institute of Standards and Technology. https://doi.org/10.6028/NIST.SP.800-145",
  "OWASP Foundation. (2025a). ~OWASP Application Security Verification Standard 5.0.0~. https://owasp.org/www-project-application-security-verification-standard/",
  "OWASP Foundation. (2025b). ~OWASP Top 10:2025~. https://owasp.org/Top10/2025/",
  "Storment, J. R., y Fuller, M. (2023). ~Cloud FinOps: Collaborative, real-time cloud value decision making~ (2.ª ed.). O'Reilly Media.",
  "Superintendencia de Industria y Comercio. (2017). ~Circular Externa 005 de 2017: transferencia internacional de datos personales~. https://normograma.dian.gov.co/dian/compilacion/docs/circular_superindustria_0005_2017.htm",
];
for (const r of refs)
  add(new Paragraph({ children: runs(r), indent: { left: 720, hanging: 720 }, spacing: { after: 100 }, alignment: AlignmentType.LEFT }));

// ---------------------------------------------------------------- Anexos
H1("Anexos");
H2("Anexo A. Manual corto de instalación y uso");
P("Resumen de `docs/MANUAL.md`. Hay tres partes: la app Android para socios, el panel web para entrenadores y administradores, y la API que guarda los datos.");
B([
  "**Servidor en un ordenador**: con Docker Desktop abierto, `docker compose up -d --build` y luego `docker compose exec api python -m app.seed` para cargar datos de ejemplo. Panel en http://localhost:8000/panel/ y salud en `/api/v1/health`. Cuentas de ejemplo con contraseña `demo1234`: gimnasios `DEMO01` (Gimnasio Demo) y `TITAN2` (Titan Fitness), cada uno con administrador, entrenador y socio.",
  "**App en un teléfono** (Android 8.0 o superior): copiar `app-release.apk`, permitir instalar desde esa fuente e instalar. Con el servidor en un ordenador, conectar por USB y ejecutar `adb reverse tcp:8000 tcp:8000`; con el servidor en la nube no hace falta.",
  "**Socio**: «Tengo un código de mi gimnasio», escribir el código, confirmar el nombre y el logo y crear la cuenta (contraseña de al menos 8 caracteres). En **Hoy**, «Empezar rutina», anotar peso y repeticiones de cada serie y «Terminar rutina». No hace falta conexión: todo se envía solo cuando vuelve la red. **Progreso** muestra sesiones del mes, adherencia, asistencia y mejores marcas.",
  "**Entrenador** (panel): **Ejercicios** (biblioteca con filtros), **Planes** (series, repeticiones y peso objetivo; un plan con socios no se puede borrar) y **Mis socios** (adherencia de las últimas 4 semanas, filtros «Adherencia baja» y «Sin plan», asignar o cambiar plan).",
  "**Administrador** (panel): todo lo del entrenador, más **Resumen** (socios activos, entrenaron hoy, adherencia media, asistencia de 7 días, socios sin asistir más de 10 días), **Socios**, **Avisos** de inactividad y **Marca de la app** (nombre, logo PNG/JPEG/WebP y color, con vista previa). El código para socios aparece en el panel y no se puede cambiar.",
]);
H2("Anexo B. Código de infraestructura como código");
(function anexoB() {
  if (!fs.existsSync(TF)) {
    MARCADOR("ANEXO B pendiente: se incluye automáticamente el contenido de infra/terraform/*.tf, user_data.sh.tftpl e infra/deploy.sh al regenerar el documento cuando existan");
    return;
  }
  const files = fs.readdirSync(TF).filter((f) => /\.(tf|tftpl)$/.test(f)).sort();
  const extra = path.join(ROOT, "infra", "deploy.sh");
  const list = files.map((f) => [`infra/terraform/${f}`, path.join(TF, f)]);
  if (fs.existsSync(extra)) list.push(["infra/deploy.sh", extra]);
  for (const [name, full] of list) {
    add(new Paragraph({ keepNext: true, spacing: { before: 120, after: 40 }, children: runs(`**${name}**`, { size: SMALL }) }));
    CODE(fs.readFileSync(full, "utf8"), 14);
  }
})();
H2("Anexo C. Capturas de consola del despliegue");
EVS.forEach((e, i) => { if (!e.inline) EVIDENCIA(e.t, e.f, i + 1, 5.8, 430); });

// ================================================================== DOCUMENTO
const portada = [
  new Paragraph({ spacing: { before: 2400, after: 120 }, alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: "GYMVISUAL", font: FONT, size: 56, bold: true, color: ACCENT })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 },
    children: [new TextRun({ text: "Diseño, automatización y despliegue de la infraestructura en AWS", font: FONT, size: 30 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 960 },
    children: [new TextRun({ text: "SaaS de seguimiento de rutinas para gimnasios pequeños y medianos", font: FONT, size: 24, italics: true, color: "4A5A70" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 80 },
    children: [new TextRun({ text: "Entregable final · Infraestructura de TI · Proyecto integrador 2026-2", font: FONT, size: 24, bold: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 720 },
    children: [new TextRun({ text: "Docente: Ing. Solangie Garavito · Facultad de Ingeniería", font: FONT, size: 22 })] }),
  ...[
    "Edwyn Stiven Posada Casadiego · 67001289",
    "David Cano Martínez · 67001275",
    "Nicolás Ríos Contreras · 67001288",
  ].map((t) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: [new TextRun({ text: t, font: FONT, size: 22 })] })),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 960 },
    children: [new TextRun({ text: "Noviembre de 2026", font: FONT, size: 22 })] }),
];

const toc = [
  new Paragraph({ spacing: { after: 200 }, children: [new TextRun({ text: "Tabla de contenido", font: FONT, size: 32, bold: true, color: ACCENT })] }),
  new TableOfContents("Tabla de contenido", { hyperlink: true, headingStyleRange: "1-2" }),
];

const footer = new Footer({
  children: [new Paragraph({
    tabStops: [{ type: TabStopType.RIGHT, position: CONTENT_W }],
    children: [
      new TextRun({ text: "GYMVISUAL · Entregable final de Infraestructura de TI", font: FONT, size: 16, color: "6B7280" }),
      new TextRun({ text: "\tPágina ", font: FONT, size: 16, color: "6B7280" }),
      new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 16, color: "6B7280" }),
    ],
  })],
});

const page = { size: { width: 12240, height: 15840 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440, footer: 600 } };

const doc = new Document({
  creator: "Equipo GYMVISUAL",
  title: "GYMVISUAL: entregable final de Infraestructura de TI",
  description: "Modelo de negocio, arquitectura, seguridad, alta disponibilidad, FinOps, IaC y despliegue en AWS",
  styles: {
    default: { document: { run: { font: FONT, size: BODY }, paragraph: { spacing: { line: 276 } } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 30, bold: true, color: ACCENT },
        paragraph: { spacing: { before: 300, after: 120 }, keepNext: true, keepLines: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, color: "2C3E55" },
        paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, keepLines: true, outlineLevel: 1 } },
      // Entradas de la tabla de contenido, compactas para que quepa en dos páginas.
      { id: "TOC1", name: "toc 1", basedOn: "Normal", next: "Normal", run: { font: FONT, size: 20, bold: true },
        paragraph: { spacing: { before: 60, after: 0, line: 240 } } },
      { id: "TOC2", name: "toc 2", basedOn: "Normal", next: "Normal", run: { font: FONT, size: 20 },
        paragraph: { spacing: { before: 0, after: 0, line: 240 }, indent: { left: 240 } } },
    ],
  },
  numbering: { config: numberingConfigs },
  sections: [
    { properties: { page }, children: portada },
    { properties: { page, pageNumbers: { start: 1 } }, footers: { default: footer }, children: [...toc, ...blocks] },
  ],
});

Packer.toBuffer(doc).then((buf) => {
  const out = path.join(HERE, "GYMVISUAL_Entregable_Final.docx");
  fs.writeFileSync(out, buf);
  console.log("Escrito", out);
  console.log(`Tablas: ${tableNo} · Figuras: ${figNo} · Evidencias: ${evidNo}`);
  console.log(`Pendientes (${pendientes.length}):`);
  for (const p of pendientes) console.log("  - " + p);
});
