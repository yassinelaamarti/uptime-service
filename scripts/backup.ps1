param(
    [string]$DbName = ""
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Push-Location $RootDir

try {
    if (-not (Test-Path ".env")) {
        throw "Fichier .env introuvable."
    }

    Get-Content ".env" | ForEach-Object {
        if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
            [Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), "Process")
        }
    }

    if (-not $DbName) {
        $DbName = if ($env:ODOO_DB_NAME) { $env:ODOO_DB_NAME } else { "upt_dev" }
    }
    $DbUser = if ($env:POSTGRES_USER) { $env:POSTGRES_USER } else { "odoo" }
    $BackupDir = Join-Path $RootDir "backups"
    New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null

    $Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $OutFile = Join-Path $BackupDir "${DbName}_${Stamp}.sql"

    docker compose exec -T -e "PGPASSWORD=$env:POSTGRES_PASSWORD" db `
        pg_dump -U $DbUser -d $DbName --no-owner --no-privileges | Out-File -FilePath $OutFile -Encoding utf8

    if (-not (Test-Path $OutFile) -or (Get-Item $OutFile).Length -eq 0) {
        throw "Échec de la sauvegarde : fichier vide."
    }
    Write-Host "Sauvegarde terminée : $OutFile ($((Get-Item $OutFile).Length) octets)"
} finally {
    Pop-Location
}
