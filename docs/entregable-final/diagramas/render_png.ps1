# Convierte cada SVG de esta carpeta en PNG (escala 2x, unos 200 dpi a 16,5 cm de ancho) con Edge sin interfaz.
# Uso: powershell -ExecutionPolicy Bypass -File docs\entregable-final\diagramas\render_png.ps1
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$tmp = Join-Path $env:TEMP "gv-edge-profile"
Get-ChildItem -Path $dir -Filter *.svg | ForEach-Object {
    $svg = Get-Content $_.FullName -Raw
    if ($svg -match 'width="(\d+)" height="(\d+)"') { $w = $Matches[1]; $h = $Matches[2] } else { $w = 1300; $h = 900 }
    $png = Join-Path $dir ($_.BaseName + ".png")
    $uri = "file:///" + ($_.FullName -replace '\\', '/')
    & $edge --headless=new --disable-gpu --hide-scrollbars --no-first-run "--user-data-dir=$tmp" `
        --force-device-scale-factor=2 "--window-size=$w,$h" "--screenshot=$png" $uri | Out-Null
    Write-Output "$($_.Name) -> $png"
}
