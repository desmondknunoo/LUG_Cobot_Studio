<#
Cubes, colour recognition, through the running myCobot Studio server.
Start Studio first (start.bat), then:

    .\examples\cubes\pick_cubes_http.ps1                     # any colour, each to its own bin
    .\examples\cubes\pick_cubes_http.ps1 -Colour red         # only red cubes
    .\examples\cubes\pick_cubes_http.ps1 -Colour blue -Bin A # only blue, all into bin A

curl equivalent (then poll GET /api/status until vision.state is "idle"):
    curl -X POST http://127.0.0.1:8770/api/connect -H "Content-Type: application/json" -d "{\"port\":\"COM3\"}"
    curl -X POST http://127.0.0.1:8770/api/vision/start -H "Content-Type: application/json" -d "{\"mode\":\"color\",\"auto\":true,\"target\":\"red\",\"bin\":\"A\"}"
#>
param(
    [ValidateSet("red", "green", "blue", "yellow", "cyan")] [string] $Colour,
    [ValidateSet("A", "B", "C", "D")] [string] $Bin,
    [string] $Port = "COM3"
)
$common = Join-Path (Split-Path $PSScriptRoot -Parent) "pick_all_http.ps1"
$args_ = @{ Mode = "color"; Port = $Port; StudioPort = 8770 }
if ($Colour) { $args_.Colour = $Colour }
if ($Bin) { $args_.Bin = $Bin }
& $common @args_
