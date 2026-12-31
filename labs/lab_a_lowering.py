"""Lab A: watch one model pass through every AOT stage and open the NPU binary.

Usage: python lab_a_lowering.py [SM8650]
"""
import json
import logging
import os
import pathlib
import subprocess
import sys

import torch
from executorch.backends.qualcomm.python import PyQnnManagerAdaptor as PyQnn
from executorch.backends.qualcomm.utils.utils import (
    generate_htp_compiler_spec,
    generate_qnn_executorch_compiler_spec,
    get_soc_to_chipset_map,
    to_edge_transform_and_lower_to_qnn,
)


class Net(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.conv = torch.nn.Conv2d(3, 8, 3, padding=1)

    def forward(self, x):
        return torch.erf(torch.relu(self.conv(x)))  # erf stays on the CPU


def ops(graph):
    return [getattr(n.target, "__name__", str(n.target)) for n in graph.nodes if n.op == "call_function"]


soc = sys.argv[1] if len(sys.argv) > 1 else "SM8650"
out = pathlib.Path("lab_a_out")
out.mkdir(exist_ok=True)
torch.manual_seed(0)
model, x = Net().eval(), torch.randn(1, 3, 16, 16)

ep = torch.export.export(model, (x,), strict=True)
print("1. ATen graph      :", ops(ep.graph))

# The partitioner and preprocess report every decision at INFO level.
logging.getLogger().setLevel(logging.INFO)
spec = generate_qnn_executorch_compiler_spec(
    soc_model=get_soc_to_chipset_map()[soc],
    backend_options=generate_htp_compiler_spec(use_fp16=True),
)
edge = to_edge_transform_and_lower_to_qnn(ep, None, spec)
logging.getLogger().setLevel(logging.WARNING)

gm = edge.exported_program().graph_module
print("2. After lowering  :", ops(gm.graph))
for name, sub in gm.named_children():
    if not hasattr(sub, "processed_bytes"):
        continue
    print(f"3. {name}: backend={sub.backend_id}, blob={len(sub.processed_bytes)} bytes")
    print("   ops inside      :", ops(sub.original_module.graph))
    # The blob is an ExecuTorch header followed by the QNN context binary.
    ctx = out / f"{name}_{soc}.bin"
    ctx.write_bytes(bytes(PyQnn.StripProtocol(sub.processed_bytes)))
    info = ctx.with_suffix(".json")
    tool = pathlib.Path(os.environ["QNN_SDK_ROOT"]) / "bin/x86_64-linux-clang/qnn-context-binary-utility"
    subprocess.run([str(tool), "--context_binary", str(ctx), "--json_file", str(info)],
                   check=True, capture_output=True)
    top = json.loads(info.read_text())["info"]
    print("4. Context binary  : socModel =", top.get("socModel"), "| buildId =", top.get("buildId"))
    for g in top["graphs"]:
        g = g["info"]
        print("   graph", g["graphName"])
        for kind in ("graphInputs", "graphOutputs"):
            for t in g[kind]:
                t = t["info"]
                print(f"   {kind[5:-1]:6} {t['name']} {t['dimensions']} {t['dataType']}")

pte = out / f"net_{soc}.pte"
pte.write_bytes(edge.to_executorch().buffer)
print("5. Saved", pte)
