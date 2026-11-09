<#
QR (ArUco-marker) cubes through the running myCobot Studio server.
Start Studio first (start.bat), then:

    .\examples\qr\pick_qr_http.ps1               # any id: 1 -> A, 2 -> B, 3 -> C, 4 -> D
    .\examples\qr\pick_qr_http.ps1 -Id 2         # only marker id 2
    .\examples\qr\pick_qr_http.ps1 -Id 3 -Bin D  # only id 3, all into bin D

curl equivalent (then poll GET /api/status until vision.state is "idle"):
    curl -X POST http://127.0.0.1:8765/api/connect -H "Content-Type: application/json" -d "{\"port\":\"COM3\"}"
    curl -X POST http://127.0.0.1:8765/api/vision/start -H "Content-Type: application/json" -d "{\"mode\":\"qr\",\"auto\":true,\"target\":\"2\",\"bin\":\"D\"}"
#>
param(
    [ValidateSet("1", "2", "3", "4")] [string] $Id,
    [ValidateSet("A", "B", "C", "D")] [string] $Bin,
    [string] $Port = "COM3"
)
$common = Join-Path (Split-Path $PSScriptRoot -Parent) "pick_all_http.ps1"
$args_ = @{ Mode = "qr"; Port = $Port }
if ($Id) { $args_.Id = $Id }
if ($Bin) { $args_.Bin = $Bin }
& $common @args_
