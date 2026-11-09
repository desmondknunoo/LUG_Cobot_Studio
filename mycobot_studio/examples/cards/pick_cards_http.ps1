<#
Flat cards, shape recognition, through the running myCobot Studio server.
Start Studio first (start.bat), then:

    .\examples\cards\pick_cards_http.ps1                        # any shape, each to its own bin
    .\examples\cards\pick_cards_http.ps1 -Shape triangle        # only triangle cards
    .\examples\cards\pick_cards_http.ps1 -Shape circle -Bin B   # only circles, all into bin B

curl equivalent (then poll GET /api/status until vision.state is "idle"):
    curl -X POST http://127.0.0.1:8765/api/connect -H "Content-Type: application/json" -d "{\"port\":\"COM3\"}"
    curl -X POST http://127.0.0.1:8765/api/vision/start -H "Content-Type: application/json" -d "{\"mode\":\"shape\",\"auto\":true,\"target\":\"triangle\",\"bin\":\"B\"}"
#>
param(
    [ValidateSet("circle", "square", "triangle", "rectangle")] [string] $Shape,
    [ValidateSet("A", "B", "C", "D")] [string] $Bin,
    [string] $Port = "COM3"
)
$common = Join-Path (Split-Path $PSScriptRoot -Parent) "pick_all_http.ps1"
$args_ = @{ Mode = "shape"; Port = $Port }
if ($Shape) { $args_.Shape = $Shape }
if ($Bin) { $args_.Bin = $Bin }
& $common @args_
