"""Lab 2: make a .pte and run it on the CPU, without and with XNNPACK."""
import torch
from executorch.backends.xnnpack.partition.xnnpack_partitioner import XnnpackPartitioner
from executorch.devtools.backend_debug import get_delegation_info
from executorch.exir import to_edge_transform_and_lower
from executorch.runtime import Runtime
from lab1_export import Small

torch.manual_seed(0)
model, x = Small().eval(), torch.randn(1, 4)
for name, parts in (("portable", []), ("xnnpack", [XnnpackPartitioner()])):
    edge = to_edge_transform_and_lower(torch.export.export(model, (x,)), partitioner=parts)
    print(f"== {name}\n" + get_delegation_info(edge.exported_program().graph_module).get_summary())
    path = f"small_{name}.pte"
    with open(path, "wb") as f:
        f.write(edge.to_executorch().buffer)
    out = Runtime.get().load_program(path).load_method("forward").execute([x])[0]
    print("max diff from PyTorch:", (out - model(x)).abs().max().item())
