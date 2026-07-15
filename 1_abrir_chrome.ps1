# ============================================================
#  PASSO 1 — Abre o Chrome com debugging remoto na porta 9222
#  Execute este script PRIMEIRO, depois logue no Google e
#  navegue até o projeto Flow com as imagens na tela.
# ============================================================

$chromePaths = @(
    "C:\Program Files\Google\Chrome\Application\chrome.exe",
    "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe"
)

$chrome = $chromePaths | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $chrome) {
    Write-Host "Chrome nao encontrado. Ajuste o caminho no script." -ForegroundColor Red
    exit
}

Write-Host "Abrindo Chrome com remote debugging na porta 9222..." -ForegroundColor Cyan
Write-Host ""
Write-Host "INSTRUCOES:" -ForegroundColor Yellow
Write-Host "  1. Faca login na sua conta Google no Chrome que vai abrir"
Write-Host "  2. Acesse labs.google/fx e abra o projeto Flow"
Write-Host "  3. Deixe a pagina com TODAS as imagens visiveis na tela"
Write-Host "  4. Execute o script 2_baixar_imagens.js com Node.js"
Write-Host ""

Start-Process $chrome -ArgumentList `
    "--remote-debugging-port=9222",
    "--user-data-dir=$env:TEMP\chrome-flow-session",
    "--no-first-run",
    "--no-default-browser-check"
