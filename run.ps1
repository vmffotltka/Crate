# CRATE 빠른 실행 (Windows PowerShell)
#   .\run.ps1              Chroma 서버 → 색인 확인 · 복원 → 웹 서버 (http://localhost:8600)
#   .\run.ps1 -Streamlit   Streamlit 화면(http://localhost:8501)도 함께 띄운다
# 처음 한 번: python -m venv .venv ; .\.venv\Scripts\pip install -r requirements.txt ; .env 에 OPENAI_API_KEY 입력
param([switch]$Streamlit, [int]$Port = 8600)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$py = ".\.venv\Scripts\python.exe"
$chroma = ".\.venv\Scripts\chroma.exe"

if (-not (Test-Path $py)) {
    Write-Host "가상환경이 없습니다. 먼저 실행하세요:" -ForegroundColor Yellow
    Write-Host "  python -m venv .venv ; .\.venv\Scripts\pip install -r requirements.txt"
    exit 1
}
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host ".env 파일을 만들었습니다. OPENAI_API_KEY 와 OPENAI_BASE_URL 을 채운 뒤 다시 실행하세요." -ForegroundColor Yellow
    exit 1
}

# 앱 서버 · 색인 스크립트가 같은 Chroma 서버를 쓰도록 (.env 값보다 우선)
$env:CHROMA_HOST = "localhost"
$env:CHROMA_PORT = "8001"

function Test-Chroma {
    try { (Invoke-WebRequest "http://localhost:8001/api/v2/heartbeat" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $false }
}

if (Test-Chroma) {
    Write-Host "[Chroma] 이미 실행 중 (8001)"
} else {
    Write-Host "[Chroma] 벡터 DB 서버를 띄웁니다 (별도 창)"
    Start-Process -FilePath $chroma -ArgumentList "run --path chroma_db --port 8001" -WindowStyle Minimized
    $ok = $false
    for ($i = 0; $i -lt 30; $i++) { Start-Sleep -Seconds 1; if (Test-Chroma) { $ok = $true; break } }
    if (-not $ok) { Write-Host "Chroma 서버가 30초 안에 뜨지 않았습니다. 별도 창의 메시지를 확인하세요." -ForegroundColor Red; exit 1 }
}

Write-Host "`n[색인] 상태 확인 · 비어 있으면 수집 캐시로 복원"
& $py -m scripts.bootstrap
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($Streamlit) {
    Write-Host "`n[Streamlit] http://localhost:8501 (별도 창)"
    Start-Process -FilePath $py -ArgumentList "-m streamlit run apps/streamlit/streamlit_app.py --server.port 8501" -WindowStyle Minimized
}

Write-Host "`n[웹] http://localhost:$Port  (종료: Ctrl+C)" -ForegroundColor Green
Start-Process "http://localhost:$Port"
& $py -m uvicorn crate.api.server:app --port $Port
