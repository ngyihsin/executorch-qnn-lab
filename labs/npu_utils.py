"""Shared helpers: lower to the NPU, run on the x86 emulator, compare results."""
import numpy as np
from executorch.backends.qualcomm.utils.utils import (
    generate_htp_compiler_spec,
    generate_qnn_executorch_compiler_spec,
    get_soc_to_chipset_map,
    to_edge_transform_and_lower_to_qnn,
)
from executorch.devtools.backend_debug import get_delegation_info
from executorch.runtime import Runtime


def lower(model, x, fp16, soc="SM8650"):
    spec = generate_qnn_executorch_compiler_spec(
        soc_model=get_soc_to_chipset_map()[soc],
        backend_options=generate_htp_compiler_spec(use_fp16=fp16),
    )
    edge = to_edge_transform_and_lower_to_qnn(model, (x,), spec)
    info = get_delegation_info(edge.exported_program().graph_module)
    return edge.to_executorch().buffer, info


def run_emulator(pte, x):
    """Run once. The .pte calls QnnBackend, which runs the x86 HTP emulator here."""
    method = Runtime.get().load_program(pte).load_method("forward")
    return method.execute([x])[0].clone()


def sqnr_db(ref, got):
    ref, got = np.asarray(ref).ravel(), np.asarray(got).ravel()
    noise = ((ref - got) ** 2).sum()
    return float("inf") if noise == 0 else 10 * np.log10((ref**2).sum() / noise)
