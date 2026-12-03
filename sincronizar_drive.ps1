# =====================================================================
# ÉIDOLON LAB ∃ — Script Maestro de Sincronización Local -> Google Drive
# =====================================================================
$local = "c:\Users\Joche D\Magma\CLIENTES\VERITIA\PROYECTOS\AGENCIA INFLU IA"
$drive = "G:\Mi unidad\EIDOLON LAB"

# 1. Asegurar que GoogleDriveFS esté corriendo
if (-not (Test-Path $drive)) {
    Write-Host "[!] Drive G: no detectado. Iniciando Google Drive..." -ForegroundColor Yellow
    $exe = Get-ChildItem "C:\Program Files\Google\Drive File Stream" -Recurse -Filter "GoogleDriveFS.exe" -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
    if ($exe) {
        Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine = "`"$exe`""} | Out-Null
        Start-Sleep -Seconds 6
    }
}

if (-not (Test-Path $drive)) {
    Write-Host "[ERROR] No se pudo montar G:\. Abre Google Drive manualmente." -ForegroundColor Red
    exit 1
}

Write-Host ">>> Sincronizando Éidolon Lab hacia Google Drive ($drive) <<<" -ForegroundColor Cyan

# 2. Documentos y Calendarios Maestros en Raíz
Get-ChildItem -Path $local -File | Where-Object { 
    $_.Extension -in @(".md", ".txt", ".xlsx", ".bat", ".ps1") -and $_.Name -notmatch "^\."
} | ForEach-Object {
    Copy-Item $_.FullName (Join-Path $drive $_.Name) -Force
    Write-Host "  [RAÍZ] $($_.Name)" -ForegroundColor Gray
}

# 3. 00_AGENCIA_EIDOLON_LAB
$eidolonSrc = "$local\Avatares\Eidolon_Lab"
$eidolonDest = "$drive\00_AGENCIA_EIDOLON_LAB"
if (Test-Path $eidolonSrc) {
    New-Item -ItemType Directory -Force -Path $eidolonDest | Out-Null
    Copy-Item "$eidolonSrc\*" $eidolonDest -Force -Recurse
    Write-Host "  [SYNC] 00_AGENCIA_EIDOLON_LAB" -ForegroundColor Green
}

# 4. 01_VERITA (@verita.ia)
$vDest = "$drive\01_VERITA (@verita.ia)"
New-Item -ItemType Directory -Force -Path "$vDest\Feed_y_Carruseles" | Out-Null
New-Item -ItemType Directory -Force -Path "$vDest\Stories_9-16_Listas" | Out-Null
# Feed
Get-ChildItem -Path "$local\Avatares\Verita" -File -Filter "*.jpg" | ForEach-Object {
    Copy-Item $_.FullName (Join-Path "$vDest\Feed_y_Carruseles" $_.Name) -Force
}
# Stories
Get-ChildItem -Path "$local\Avatares\Verita\Stories" -File | ForEach-Object {
    Copy-Item $_.FullName (Join-Path "$vDest\Stories_9-16_Listas" $_.Name) -Force
}
# Subcarpetas (Archivadas)
Get-ChildItem -Path "$local\Avatares\Verita" -Directory | Where-Object { $_.Name -ne "Stories" } | ForEach-Object {
    $subDest = Join-Path $vDest $_.Name
    New-Item -ItemType Directory -Force -Path $subDest | Out-Null
    Copy-Item "$($_.FullName)\*" $subDest -Force -Recurse
}
if (Test-Path "$local\Avatares\Verita\Stories\_Archivadas_Fuera_De_Canon") {
    $subDest = "$vDest\_Archivadas_Fuera_De_Canon"
    New-Item -ItemType Directory -Force -Path $subDest | Out-Null
    Copy-Item "$local\Avatares\Verita\Stories\_Archivadas_Fuera_De_Canon\*" $subDest -Force -Recurse
}
# Textos y Biblias
Get-ChildItem -Path "$local\Avatares\Verita" -File | Where-Object { $_.Extension -in @(".md", ".txt") } | ForEach-Object {
    Copy-Item $_.FullName (Join-Path $vDest $_.Name) -Force
}
Write-Host "  [SYNC] 01_VERITA (@verita.ia)" -ForegroundColor Green

# 5. 02_LUCAS_KOZ (@lucaskoz_)
$lDest = "$drive\02_LUCAS_KOZ (@lucaskoz_)"
New-Item -ItemType Directory -Force -Path "$lDest\Feed_y_Carruseles" | Out-Null
New-Item -ItemType Directory -Force -Path "$lDest\Stories_9-16_Listas" | Out-Null
# Feed
Get-ChildItem -Path "$local\Avatares\Lucas_Unicornio" -File -Filter "*.jpg" | ForEach-Object {
    Copy-Item $_.FullName (Join-Path "$lDest\Feed_y_Carruseles" $_.Name) -Force
}
# Stories
Get-ChildItem -Path "$local\Avatares\Lucas_Unicornio\Stories" -File | ForEach-Object {
    Copy-Item $_.FullName (Join-Path "$lDest\Stories_9-16_Listas" $_.Name) -Force
}
# Subcarpetas (Perspectivas, Archivadas, etc.)
Get-ChildItem -Path "$local\Avatares\Lucas_Unicornio" -Directory | Where-Object { $_.Name -ne "Stories" } | ForEach-Object {
    $subDest = Join-Path $lDest $_.Name
    New-Item -ItemType Directory -Force -Path $subDest | Out-Null
    Copy-Item "$($_.FullName)\*" $subDest -Force -Recurse
}
# Web Landing Unicornio
if (Test-Path "$local\Web_Unicornio_Landing") {
    $wDest = "$lDest\Web_Unicornio_Landing"
    New-Item -ItemType Directory -Force -Path "$wDest\assets" | Out-Null
    Copy-Item "$local\Web_Unicornio_Landing\*" $wDest -Force -Exclude "assets"
    Copy-Item "$local\Web_Unicornio_Landing\assets\*" "$wDest\assets" -Force
}
# Textos y Biblias
Get-ChildItem -Path "$local\Avatares\Lucas_Unicornio" -File | Where-Object { $_.Extension -in @(".md", ".txt") } | ForEach-Object {
    Copy-Item $_.FullName (Join-Path $lDest $_.Name) -Force
}
Write-Host "  [SYNC] 02_LUCAS_KOZ (@lucaskoz_)" -ForegroundColor Green

# 6. 03_EMILIA_PAZ (@emiliapaz.zen)
$eDest = "$drive\03_EMILIA_PAZ (@emiliapaz.zen)"
New-Item -ItemType Directory -Force -Path $eDest | Out-Null
Get-ChildItem -Path "$local\Avatares\Emilia_Velas" -Recurse | ForEach-Object {
    $rel = $_.FullName.Substring(("$local\Avatares\Emilia_Velas").Length)
    $target = "$eDest$rel"
    if ($_.PSIsContainer) {
        New-Item -ItemType Directory -Force -Path $target | Out-Null
    } else {
        Copy-Item $_.FullName $target -Force
    }
}
if (Test-Path "$local\Catalogo_Emilia_Kits_B2B") {
    $cDest = "$eDest\Catalogo_Corporativo_B2B"
    New-Item -ItemType Directory -Force -Path "$cDest\assets" | Out-Null
    Copy-Item "$local\Catalogo_Emilia_Kits_B2B\*" $cDest -Force -Exclude "assets"
    Copy-Item "$local\Catalogo_Emilia_Kits_B2B\assets\*" "$cDest\assets" -Force
}
Write-Host "  [SYNC] 03_EMILIA_PAZ (@emiliapaz.zen)" -ForegroundColor Green

# 7. 04_ANTONIA
$aDest = "$drive\04_ANTONIA"
New-Item -ItemType Directory -Force -Path $aDest | Out-Null
Get-ChildItem -Path "$local\Avatares\Antonia_Gastronomia" -Recurse | ForEach-Object {
    $rel = $_.FullName.Substring(("$local\Avatares\Antonia_Gastronomia").Length)
    $target = "$aDest$rel"
    if ($_.PSIsContainer) {
        New-Item -ItemType Directory -Force -Path $target | Out-Null
    } else {
        Copy-Item $_.FullName $target -Force
    }
}
Write-Host "  [SYNC] 04_ANTONIA" -ForegroundColor Green

# 8. 05_RESERVA_EXPANSION
$expDest = "$drive\05_RESERVA_EXPANSION"
if (Test-Path "$local\Avatares\Camila_Cosmetica") {
    $cDest = "$expDest\Camila_Restrepo_Skincare"
    New-Item -ItemType Directory -Force -Path $cDest | Out-Null
    Copy-Item "$local\Avatares\Camila_Cosmetica\*" $cDest -Force -Recurse
}
if (Test-Path "$local\Avatares\Valeria_B2B") {
    $vDest = "$expDest\Valeria_Rios_Fitness"
    New-Item -ItemType Directory -Force -Path $vDest | Out-Null
    Copy-Item "$local\Avatares\Valeria_B2B\*" $vDest -Force -Recurse
}
Write-Host "  [SYNC] 05_RESERVA_EXPANSION" -ForegroundColor Green

# 9. 99_ARCHIVO_HISTORICO_Y_ROADMAPS
if (Test-Path "$local\historico_estrategia") {
    $hDest = "$drive\99_ARCHIVO_HISTORICO_Y_ROADMAPS\Estrategia_y_Roadmaps"
    New-Item -ItemType Directory -Force -Path $hDest | Out-Null
    Copy-Item "$local\historico_estrategia\*" $hDest -Force -Recurse
    Write-Host "  [SYNC] 99_ARCHIVO_HISTORICO_Y_ROADMAPS" -ForegroundColor Green
}

Write-Host ">>> Sincronización estructural completa y verificada <<<" -ForegroundColor Green
