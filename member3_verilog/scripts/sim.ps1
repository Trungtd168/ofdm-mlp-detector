param([ValidateSet(1,16)][int]$Count=16)
$ErrorActionPreference='Stop'
$bin = 'D:\Xilinx\2025.2\Vivado\bin'
Push-Location "$PSScriptRoot\..\build"
try {
  & "$bin\xvlog.bat" ../rtl/mlp.v ../tb/test.v
  if ($LASTEXITCODE) {throw 'xvlog'}
  & "$bin\xelab.bat" work.test -generic_top ("`"count=$Count`"") -s "tb$Count" -debug typical
  if ($LASTEXITCODE) {throw 'xelab'}
  $log="../reports/xsim$Count.log"
  if ($Count -eq 1) {
    & "$bin\xsim.bat" tb1 -tclbatch ../scripts/wave.tcl -wdb demo.wdb -log $log
  } else {
    & "$bin\xsim.bat" tb16 -runall -log $log
  }
  if ($LASTEXITCODE -or !(Select-String -Path $log -SimpleMatch "PASS symbols=$Count ")) {throw 'XSim incomplete'}
} finally { Pop-Location }
