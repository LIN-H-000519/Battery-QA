param(
    [string]$Database = "battery_qa",
    [string]$User = "battery_qa_user",
    [string]$HostName = "127.0.0.1",
    [int]$Port = 3306,
    [switch]$WriteEnv
)

$ErrorActionPreference = "Stop"

$mysqlCommand = Get-Command mysql -ErrorAction SilentlyContinue
$mysqlPath = if ($mysqlCommand) { $mysqlCommand.Source } else { $null }

if (-not $mysqlPath) {
    $service = Get-CimInstance Win32_Service |
        Where-Object { $_.Name -like "MySQL*" -and $_.PathName -match "mysqld\.exe" } |
        Select-Object -First 1
    if ($service -and $service.PathName -match '"([^"]*mysqld\.exe)"') {
        $candidate = Join-Path (Split-Path $matches[1] -Parent) "mysql.exe"
        if (Test-Path $candidate) {
            $mysqlPath = $candidate
        }
    }
}

if (-not $mysqlPath) {
    throw "mysql command was not found. Install MySQL Server 8.x or add its bin directory to PATH first."
}

$rootUser = Read-Host "MySQL admin user" 
$rootPassword = Read-Host "MySQL admin password" -AsSecureString
$projectPassword = Read-Host "Password for project user '$User'" -AsSecureString

$rootPlain = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($rootPassword)
)
$projectPlain = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($projectPassword)
)

$escapedProjectPassword = $projectPlain.Replace("'", "''")
$sql = @"
CREATE DATABASE IF NOT EXISTS $Database CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '$User'@'localhost' IDENTIFIED BY '$escapedProjectPassword';
CREATE USER IF NOT EXISTS '$User'@'127.0.0.1' IDENTIFIED BY '$escapedProjectPassword';
ALTER USER '$User'@'localhost' IDENTIFIED BY '$escapedProjectPassword';
ALTER USER '$User'@'127.0.0.1' IDENTIFIED BY '$escapedProjectPassword';
GRANT ALL PRIVILEGES ON $Database.* TO '$User'@'localhost';
GRANT ALL PRIVILEGES ON $Database.* TO '$User'@'127.0.0.1';
FLUSH PRIVILEGES;
"@

$sql | & $mysqlPath -h $HostName -P $Port -u $rootUser "-p$rootPlain"

if ($WriteEnv) {
    $envPath = Join-Path (Get-Location) ".env"
    if (-not (Test-Path $envPath)) {
        Copy-Item ".env.example" $envPath
    }

    $content = Get-Content $envPath -Raw
    $replacements = @{
        "MYSQL_HOST=.*" = "MYSQL_HOST=$HostName"
        "MYSQL_PORT=.*" = "MYSQL_PORT=$Port"
        "MYSQL_USER=.*" = "MYSQL_USER=$User"
        "MYSQL_PASSWORD=.*" = "MYSQL_PASSWORD=$projectPlain"
        "MYSQL_DATABASE=.*" = "MYSQL_DATABASE=$Database"
    }

    foreach ($pattern in $replacements.Keys) {
        if ($content -match "(?m)^$pattern$") {
            $content = [regex]::Replace($content, "(?m)^$pattern$", $replacements[$pattern])
        } else {
            $content += "`n$($replacements[$pattern])"
        }
    }
    Set-Content -Path $envPath -Value $content -Encoding utf8
    Write-Host "Updated local .env with MySQL settings. Do not commit .env."
}

Write-Host "MySQL database '$Database' and user '$User' are ready."
