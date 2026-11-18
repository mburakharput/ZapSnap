[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$Version
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if ($Version -cnotmatch '^[0-9]+(\.[0-9]+){2,3}$') {
    throw 'Geçersiz sürüm. -Version X.Y.Z (ör. 1.0.0) kullanın.'
}
$parts = $Version.Split('.')
foreach ($part in $parts) {
    [int]$number = 0
    if (-not [int]::TryParse($part, [ref]$number) -or $number -gt 65535) {
        throw 'Geçersiz Windows ürün sürümü: her sayı 0 ile 65535 arasında olmalıdır.'
    }
}
Push-Location $root
try {
    $python = Join-Path $root '.venv\Scripts\python.exe'
    if (-not (Test-Path $python)) { $python = 'python' }
    & $python -m pip install -r (Join-Path $root 'requirements-build.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Derleme bağımlılıkları hazırlanamadı.' }
    & $python (Join-Path $root 'packaging\build_windows.py') --version $Version
    if ($LASTEXITCODE -ne 0) { throw "Uygulama derlemesi veya testleri başarısız. Çıkış kodu: $LASTEXITCODE" }
}
catch {
    Write-Error $_
    exit 1
}
finally {
    Pop-Location
}
