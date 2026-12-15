param([ValidateSet('demo','sim','fpga','all')][string]$Mode='all')
$ErrorActionPreference='Stop'
Push-Location "$PSScriptRoot\.."
try {
  $python = '..\.venv\Scripts\python.exe'
  $env:PYTHONUTF8='1'
  New-Item -ItemType Directory -Force -Path build,reports | Out-Null
  & $python ../member2_fixed_point/verify_handover.py | Tee-Object reports/handover.log
  if ($LASTEXITCODE) { throw 'verify_handover' }
  & $python scripts/prepare.py
  if ($LASTEXITCODE) { throw 'prepare' }
  if ($Mode -ne 'fpga') { & ./scripts/sim.ps1 -Count 1 }
  if ($Mode -in 'sim','all') { & ./scripts/sim.ps1 -Count 16 }
  if ($Mode -in 'fpga','all') {
    Set-Location build
    & 'D:\Xilinx\2025.2\Vivado\bin\vivado.bat' -mode batch -source ../scripts/flow.tcl -log ../reports/vivado.log -nojournal
    if ($LASTEXITCODE) { throw 'Vivado' }
    & 'D:\Xilinx\2025.2\Vivado\bin\vivado.bat' -mode batch -source ../scripts/fix_hold.tcl -log ../reports/fix_hold.log -nojournal
    if ($LASTEXITCODE) { throw 'Vivado hold optimization' }
  }
} finally { Pop-Location }
