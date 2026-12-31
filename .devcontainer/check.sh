#!/usr/bin/env bash
# Run every lab and check its key result. It takes a few minutes on two cores.
set -uo pipefail
cd "$(dirname "$0")"; . ./env.sh; cd ../labs
bad=0
run() { # run "<expected text>" command...
  local want="$1"; shift; local log; log=$("$@" 2>&1); local rc=$?
  if [ $rc = 0 ] && grep -qF -- "$want" <<<"$log"; then echo "PASS  $*"
  else echo "FAIL  $* (exit $rc, expected: $want)"; tail -25 <<<"$log"; bad=1; fi
}
run "BranchFixed: exported" python lab1_export.py
run "Total delegated subgraphs: 1" python lab2_cpu.py
run "socModel = 69" python lab_a_lowering.py SM8750
run "socModel = 57" python lab_a_lowering.py SM8650
run "native_call_erf.out" python lab_b_runtime.py
run "Total delegated subgraphs: 2" python lab_c_builder.py removed
run "Total delegated subgraphs: 1" python lab_c_builder.py mine
run "Total delegated subgraphs: 2" python lab11_fallback.py erf
run "Total delegated subgraphs: 1" python lab11_fallback.py erf_tanh
run "B conversion error   (emulator vs PyTorch quantized): 42" python lab12_quant.py 8a8w
run "B conversion error   (emulator vs PyTorch quantized): 77" python lab12_quant.py 16a8w
exit $bad
