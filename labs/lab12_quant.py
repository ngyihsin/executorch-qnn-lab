"""Lab 12: quantize a small CNN yourself and separate the two sources of error."""
import os
import sys

import torch
from executorch.backends.qualcomm.export_utils import make_quantizer
from executorch.backends.qualcomm.quantizer.quantizer import QuantDtype
from npu_utils import lower, run_emulator, sqnr_db
from torchao.quantization.pt2e.quantize_pt2e import convert_pt2e, prepare_pt2e

dtype = sys.argv[1] if len(sys.argv) > 1 else "8a8w"
torch.manual_seed(0)
# Homework: size 32 and pool 8 change the B result. Set SIZE=32 POOL=8 in the shell.
SIZE, POOL = int(os.environ.get("SIZE", 28)), int(os.environ.get("POOL", 7))
model = torch.nn.Sequential(
    torch.nn.Conv2d(3, 8, 3, padding=1), torch.nn.ReLU(), torch.nn.AvgPool2d(POOL),
    torch.nn.Flatten(), torch.nn.Linear(8 * (SIZE // POOL) ** 2, 16),
).eval()
x = torch.randn(1, 3, SIZE, SIZE)

quantizer = make_quantizer(quant_dtype=getattr(QuantDtype, "use_" + dtype), soc_model="SM8650")
m = torch.export.export(model, (x,), strict=True).module()
m = prepare_pt2e(m, quantizer)            # 1. insert observers
for _ in range(16):                       # 2. calibrate: observe value ranges
    m(torch.randn(1, 3, SIZE, SIZE))
m = convert_pt2e(m)                       # 3. replace observers with quantize/dequantize

with torch.no_grad():
    fp, q = model(x), m(x)
pte, info = lower(m, x, fp16=False)
got = run_emulator(pte, x)
print(info.get_summary())
print(f"A quantization loss  (PyTorch quantized vs float):    {sqnr_db(fp, q):.1f} dB")
print(f"B conversion error   (emulator vs PyTorch quantized): {sqnr_db(q, got):.1f} dB")
print(f"C total error        (emulator vs float):             {sqnr_db(fp, got):.1f} dB")
