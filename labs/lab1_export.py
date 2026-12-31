"""Lab 1: export a model; then see why a data-dependent branch fails."""
import torch


class Small(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.fc = torch.nn.Linear(4, 2)

    def forward(self, x):
        return torch.relu(self.fc(x))


class Branch(torch.nn.Module):
    def forward(self, x):
        if x.sum() > 0:
            return x + 1
        return x - 1


class BranchFixed(torch.nn.Module):
    def forward(self, x):
        return torch.where(x.sum() > 0, x + 1, x - 1)


if __name__ == "__main__":
    x = (torch.randn(1, 4),)
    print(torch.export.export(Small().eval(), x))
    try:
        torch.export.export(Branch(), x)
        print("Branch: exported")
    except Exception as e:
        print("Branch: export failed:", type(e).__name__, str(e).splitlines()[0])
    torch.export.export(BranchFixed(), x)
    print("BranchFixed: exported")
