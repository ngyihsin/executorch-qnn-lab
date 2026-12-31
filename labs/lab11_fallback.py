"""Lab 11: see one unsupported op split the graph, then replace it."""
import sys

import torch
from npu_utils import lower, run_emulator

OPS = {
    "relu": torch.relu,
    "erf": torch.erf,  # the partitioner leaves this on the CPU
    "erf_tanh": lambda x: torch.tanh(1.2 * x),  # approximation of erf, supported
}


class Net(torch.nn.Module):
    def __init__(self, op):
        super().__init__()
        self.a, self.b, self.op = torch.nn.Linear(8, 8), torch.nn.Linear(8, 8), op

    def forward(self, x):
        return self.b(self.op(self.a(x)))


name = sys.argv[1] if len(sys.argv) > 1 else "relu"
torch.manual_seed(0)
model = Net(OPS[name]).eval()
x = torch.randn(1, 8)
pte, info = lower(model, x, fp16=True)
print(info.get_summary())
print(info.get_operator_delegation_dataframe().to_string())
got = run_emulator(pte, x)
with torch.no_grad():
    print("max diff, emulator vs this model in PyTorch:", (got - model(x)).abs().max().item())
    if name == "erf_tanh":
        model.op = torch.erf
        print("max diff, emulator vs original erf model:  ", (got - model(x)).abs().max().item())
