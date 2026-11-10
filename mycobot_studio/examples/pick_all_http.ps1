<#
Pick all cubes through the running myCobot Studio server (http://127.0.0.1:8770).
Start Studio first (start.bat), then:

    .\examples\pick_all_http.ps1                      # any colour, each to its own bin
    .\examples\pick_all_http.ps1 -Colour red          # only red cubes
    .\examples\pick_all_http.ps1 -Colour blue -Bin A  # only blue, all into bin A
    .\examples\pick_all_http.ps1 -Mode shape          # shape recognition (flat cards), any shape
    .\examples\pick_all_http.ps1 -Shape triangle -Bin B   # only triangle cards, all into bin B

The same calls with curl:
    curl -X POST http://127.0.0.1:8770/api/connect -H "Content-Type: application/json" -d "{\"port\":\"COM3\"}"
    curl -X POST http://127.0.0.1:8770/api/vision/start -H "Content-Type: application/json" -d "{\"mode\":\"color\",\"auto\":true,\"target\":\"red\",\"bin\":\"A\"}"
    curl http://127.0.0.1:8770/api/status            (poll; vision.picks counts the picks)
    curl -X POST http://127.0.0.1:8770/api/vision/stop
#>
param(
    [ValidateSet("color", "shape", "qr")] [string] $Mode = "color",
    [ValidateSet("1", "2", "3", "4")] [string] $Id,                                # ArUco-marker cubes; implies -Mode qr
    [ValidateSet("red", "green", "blue", "yellow", "cyan")] [string] $Colour,
    [ValidateSet("circle", "square", "triangle", "rectangle")] [string] $Shape,   # flat cards; implies -Mode shape
    [ValidateSet("A", "B", "C", "D")] [string] $Bin,
    [string] $Port = "COM3",
    [int] $IdleSeconds = 6,
    [ValidateRange(1, 65535)] [int] $StudioPort = 8770,
    [ValidateRange(-1, 55)] [int] $DropLowerMm = -1    # mm to lower into the bin before release; -1 = Studio's release height
)
$base = "http://127.0.0.1:$StudioPort/api"
function Post($path, $body) {
    Invoke-RestMethod -Method Post -Uri "$base/$path" -ContentType "application/json" -Body ($body | ConvertTo-Json)
}

Post "connect" @{ port = $Port } | Out-Null
Post "cmd" @{ name = "sync_send_angles"; args = @(@(0.61, 45.87, -92.37, -41.3, 2.02, 9.58), 40) } | Out-Null

if ($Shape) { $Mode = "shape" }
if ($Id) { $Mode = "qr" }
$start = @{ mode = $Mode; auto = $true }
$target = @{ shape = $Shape; qr = $Id; color = $Colour }[$Mode]
if ($target) { $start.target = $target }
if ($Bin) { $start.bin = $Bin }
if ($DropLowerMm -ge 0) { $start.drop_lower_mm = $DropLowerMm }
Post "vision/start" $start | Out-Null
Write-Host "picking ($Mode$(if ($Colour) { ", $Colour" })$(if ($Bin) { ", bin $Bin" }))... Ctrl-C to abort"

$picks0 = (Invoke-RestMethod "$base/status").vision.picks
$lastSeen = Get-Date
while ($true) {
    Start-Sleep -Milliseconds 500
    $s = (Invoke-RestMethod "$base/status").vision
    if ($s.state -ne "detecting") { $lastSeen = Get-Date }          # calibrating or picking
    elseif ($s.detail -ne "no object") { $lastSeen = Get-Date }     # a cube is in view
    elseif ((Get-Date) - $lastSeen -gt [TimeSpan]::FromSeconds($IdleSeconds)) { break }
    if ($s.state -eq "error") { Write-Host "error: $($s.detail)"; break }
}
Post "vision/stop" @{} | Out-Null
$picks = (Invoke-RestMethod "$base/status").vision.picks - $picks0
Write-Host "done: $picks cube(s) picked"
