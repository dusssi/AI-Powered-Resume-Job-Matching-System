[CmdletBinding()]
param(
    [string]$FrontendUrl = "http://127.0.0.1:5173",
    [string]$BackendUrl = "http://127.0.0.1:8000"
)

$ErrorActionPreference = "Stop"
$script:Passed = 0
$script:Failed = 0

function Test-HttpStatus {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$Uri,
        [Parameter(Mandatory = $true)][int[]]$ExpectedStatus
    )
    try {
        $response = Invoke-WebRequest -Uri $Uri -Method Get -UseBasicParsing -TimeoutSec 10
        $actual = [int]$response.StatusCode
    }
    catch {
        $actual = 0
        if ($_.Exception.Response -and $_.Exception.Response.StatusCode) {
            $actual = [int]$_.Exception.Response.StatusCode
        }
        elseif ($_.Exception.Message -match "\((\d{3})\)") {
            $actual = [int]$Matches[1]
        }
    }
    if ($ExpectedStatus -contains $actual) {
        $script:Passed++
        Write-Host "[PASS] $Name (HTTP $actual)" -ForegroundColor Green
    }
    else {
        $script:Failed++
        Write-Host "[FAIL] $Name (expected $($ExpectedStatus -join " or "), got $actual)" -ForegroundColor Red
    }
}

Write-Host "`nCareerMatch AI - read-only local smoke tests" -ForegroundColor Cyan
Write-Host "Frontend: $FrontendUrl"
Write-Host "Backend : $BackendUrl"
Write-Host "No account, resume, application, or database records will be created.`n"

Test-HttpStatus -Name "Frontend home responds" -Uri "$FrontendUrl/" -ExpectedStatus @(200)
Test-HttpStatus -Name "Candidate login route serves the SPA" -Uri "$FrontendUrl/login" -ExpectedStatus @(200)
Test-HttpStatus -Name "Recruiter route serves the SPA shell" -Uri "$FrontendUrl/recruiter" -ExpectedStatus @(200)
Test-HttpStatus -Name "Backend health/root endpoint responds" -Uri "$BackendUrl/" -ExpectedStatus @(200)
Test-HttpStatus -Name "Profile API rejects unauthenticated access" -Uri "$BackendUrl/profile/me" -ExpectedStatus @(401)
Test-HttpStatus -Name "Recruiter analytics API rejects unauthenticated access" -Uri "$BackendUrl/recruiter/analytics" -ExpectedStatus @(401)

Write-Host "`nResults: $script:Passed passed, $script:Failed failed." -ForegroundColor Cyan
if ($script:Failed -gt 0) { exit 1 }
exit 0
