"""Lab C: remove the relu op builder, watch relu fall back, then write your own.

Usage: python lab_c_builder.py removed | mine | original
No ExecuTorch source file changes: the lab edits the builder registry in memory.
"""
import sys

import executorch.backends.qualcomm.python.PyQnnManagerAdaptor as PyQnn
import torch
from executorch.backends.qualcomm.builders import node_visitor_manager as registry
from executorch.backends.qualcomm.builders.node_visitor import NodeVisitor
from executorch.backends.qualcomm.builders.qnn_constants import (
    QNN_OP_PACKAGE_NAME_QTI_AISW,
    OpRelu,
)
from npu_utils import lower, run_emulator

mode = sys.argv[1] if len(sys.argv) > 1 else "removed"
if mode != "original":
    del registry._node_visitor_dict["aten.relu.default"]

if mode == "mine":

    @registry.register_node_visitor
    class MyRelu(NodeVisitor):
        target = ["aten.relu.default"]

        def define_node(self, node, nodes_to_wrappers):
            print("MyRelu.define_node called for", node)
            native = PyQnn.Qnn_TensorType_t.QNN_TENSOR_TYPE_NATIVE
            # 1. Describe the input and output tensors to QNN.
            src = self.get_node(node.args[0])
            inp = self.define_tensor(src, node, self.get_tensor(src, node), native, nodes_to_wrappers)
            out = self.define_tensor(node, node, self.get_tensor(node, node), native, nodes_to_wrappers)
            # 2. Create the QNN op and connect the tensors.
            op = PyQnn.PyQnnOpWrapper(node.name, QNN_OP_PACKAGE_NAME_QTI_AISW, OpRelu.op_name)
            op.AddInputTensors([inp])
            op.AddOutputTensors([out])
            return op


torch.manual_seed(0)
model = torch.nn.Sequential(torch.nn.Linear(8, 8), torch.nn.ReLU(), torch.nn.Linear(8, 8)).eval()
x = torch.randn(1, 8)
pte, info = lower(model, x, fp16=True)
print(info.get_summary())
got = run_emulator(pte, x)
with torch.no_grad():
    print("max diff from PyTorch:", (got - model(x)).abs().max().item())
