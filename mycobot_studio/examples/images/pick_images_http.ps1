<#
Picture cards through the running myCobot Studio server (recognise, announce, pick into the card's bin).
Start Studio first (start.bat), then:

    .\examples\images\pick_images_http.ps1                    # every card
    .\examples\images\pick_images_http.ps1 -Card tomatoes     # only cards whose name contains "tomatoes"
    .\examples\images\pick_images_http.ps1 -Bin A             # all into bin A

Camera + voice only (no arm):
    curl "http://127.0.0.1:8765/api/recognise?mode=image&timeout=15"       -> {"label": "shrimp"}
    curl -X POST http://127.0.0.1:8765/api/say -H "Content-Type: application/json" -d "{\"text\":\"shrimp\",\"lang\":\"tw\"}"
#>
param(
    [string] $Card,
    [ValidateSet("A", "B", "C", "D")] [string] $Bin,
    [string] $Port = "COM3"
)
$base = "http://127.0.0.1:8765/api"
function Post($path, $body) { Invoke-RestMethod -Method Post -Uri "$base/$path" -ContentType "application/json" -Body ($body | ConvertTo-Json) }
Post "connect" @{ port = $Port } | Out-Null
Post "cmd" @{ name = "sync_send_angles"; args = @(@(0.61, 45.87, -92.37, -41.3, 2.02, 9.58), 40) } | Out-Null
$start = @{ mode = "image"; auto = $true }
if ($Card) { $start.target = $Card }
if ($Bin) { $start.bin = $Bin }
Post "vision/start" $start | Out-Null
$picks0 = (Invoke-RestMethod "$base/status").vision.picks
$lastSeen = Get-Date
while ($true) {
    Start-Sleep -Milliseconds 500
    $s = (Invoke-RestMethod "$base/status").vision
    if ($s.state -ne "detecting" -or $s.detail -ne "no object") { $lastSeen = Get-Date }
    elseif ((Get-Date) - $lastSeen -gt [TimeSpan]::FromSeconds(6)) { break }
    if ($s.state -eq "error") { Write-Host "error: $($s.detail)"; break }
}
Post "vision/stop" @{} | Out-Null
Write-Host "done: $((Invoke-RestMethod "$base/status").vision.picks - $picks0) card(s) picked"
