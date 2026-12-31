"""Lab B: load Lab A's .pte, run it, and measure the NPU part and the CPU part.

Usage: python lab_b_runtime.py [SM8650]     Run lab_a_lowering.py first.
"""
import pathlib
import sys
import time

import torch
from executorch.devtools import Inspector
from executorch.runtime import Runtime

soc = sys.argv[1] if len(sys.argv) > 1 else "SM8650"
out = pathlib.Path("lab_a_out")
pte = out / f"net_{soc}.pte"
if not pte.exists():
    sys.exit(f"{pte} is missing. Run: python lab_a_lowering.py {soc}")


def say(text):
    print(f"\n### {text}", flush=True)


# The same seed and order as Lab A give the same weights and the same input.
torch.manual_seed(0)
conv, x = torch.nn.Conv2d(3, 8, 3, padding=1), torch.randn(1, 3, 16, 16)
with torch.no_grad():
    expected = torch.erf(torch.relu(conv(x)))

rt = Runtime.get()
say("1. register: backends in this process")
print(rt.backend_registry.registered_backend_names)

# A runtime option. It reaches QnnExecuTorchBackend::set_option.
rt.backend_registry.set_option("QnnBackend", {"qnn_runtime_profile_level": 2})
program = rt.load_program(pte, enable_etdump=True, debug_buffer_size=1_000_000)

say("2. load_method: QnnBackend init")
t0 = time.perf_counter()
method = program.load_method("forward")
t1 = time.perf_counter()

say("3. execute: 5 times")
for _ in range(5):
    got = method.execute([x])[0]
t2 = time.perf_counter()
print(f"load {1000 * (t1 - t0):.1f} ms, one run {1000 * (t2 - t1) / 5:.1f} ms (emulator, not a phone)")
print("max diff from PyTorch:", (got - expected).abs().max().item())

say("4. profile")
etdump = out / "etdump.etdp"
program.write_etdump_result_to_file(str(etdump), str(out / "debug.bin"))
df = Inspector(etdump_path=str(etdump)).to_dataframe()
print(df[["event_block_name", "event_name", "avg (ms)"]].to_string())

say("5. destroy")
del got, method, program
