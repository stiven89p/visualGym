# Paso 1 (una sesión de Word): actualiza la tabla de contenido, cuenta páginas y guarda el .docx.
# Paso 2 (otra sesión, documento abierto en solo lectura): exporta el PDF. Hacerlo en la misma
# sesión que actualizó la tabla resultó muchísimo más lento.
# Uso: powershell -ExecutionPolicy Bypass -File docs\entregable-final\exportar_pdf.ps1
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$docx = Join-Path $dir "GYMVISUAL_Entregable_Final.docx"
$pdf = Join-Path $dir "GYMVISUAL_Entregable_Final.pdf"

# Páginas (numeración del pie) de los títulos de nivel 1, buscando por el estilo Título 1 (wdStyleHeading1 = -2).
function Get-H1Pages($doc) {
    $pages = @{}
    $r = $doc.Content
    $last = -1
    for ($i = 0; $i -lt 60; $i++) {
        $f = $r.Find
        $f.ClearFormatting(); $f.Text = ""; $f.Format = $true; $f.Style = $doc.Styles.Item(-2); $f.Forward = $true; $f.Wrap = 0
        if (-not $f.Execute()) { break }
        if ($r.Start -le $last) { break }
        $last = $r.Start
        $t = $r.Text.Trim()
        if (-not $pages.ContainsKey($t)) { $pages[$t] = $r.Information(1) }
        $r.Collapse(0)
        $r.Move(4, 1) | Out-Null
        $r.End = $doc.Content.End
    }
    return $pages
}

$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {
    $d = $w.Documents.Open($docx, $false, $false, $false)
    $d.Repaginate()
    foreach ($t in $d.TablesOfContents) { $t.Update() }
    $d.Repaginate()
    $total = $d.ComputeStatistics(2)
    $h = Get-H1Pages $d
    $d.Save()
    $d.Close($false)
} finally {
    $w.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($w) | Out-Null
}
$h.GetEnumerator() | Sort-Object Value | ForEach-Object { Write-Output ("  {0,4}  {1}" -f $_.Value, $_.Key) }
$ini = $h["1. Resumen ejecutivo"]; $ref = $h["12. Referencias"]
Write-Output "Páginas totales (con portada): $total"
Write-Output "Páginas de contenido (de 1. Resumen hasta la página donde empieza 12. Referencias, incluida): $($ref - $ini + 1)"

# La exportación corre en un proceso aparte (Start-Job): desde esta misma sesión Word tardaba
# más de diez minutos y en un job tarda menos de uno.
$job = Start-Job -ArgumentList $docx, $pdf -ScriptBlock {
    param($docx, $pdf)
    $w = New-Object -ComObject Word.Application
    $w.Visible = $false
    $w.DisplayAlerts = 0
    try {
        $d = $w.Documents.Open($docx, $false, $true, $false)
        # archivo, PDF, no abrir, impresión, todo, desde, hasta, contenido, propiedades, IRM,
        # marcadores desde títulos, sin etiquetas de estructura, fuentes como mapa de bits, no PDF/A
        $d.ExportAsFixedFormat($pdf, 17, $false, 0, 0, 1, 1, 0, $true, $true, 1, $false, $true, $false)
        $d.Close($false)
        "PDF: $pdf"
    } finally {
        $w.Quit()
    }
}
Wait-Job $job -Timeout 900 | Out-Null
Receive-Job $job
