#!/usr/bin/env bash
# Install ExecuTorch and the x86 part of the QNN SDK. Safe to run again.
# The SDK comes from Qualcomm. Its licence is LICENSE.pdf in the SDK folder.
set -euo pipefail
cd "$(dirname "$0")"
LAB_HOME="${LAB_HOME:-$HOME/qnn-lab}"
QNN=2.51.0.260929
SHA=9b4ca798902f02a2543857f5de4d233830c044d19701b92fc66a12fdc292211f
URL=https://softwarecenter.qualcomm.com/api/download/software/sdks/Qualcomm_AI_Runtime_Community/All/$QNN/v$QNN.zip
mkdir -p "$LAB_HOME"

install_python() {
  [ -x "$LAB_HOME/venv/bin/pip" ] || python3 -m venv "$LAB_HOME/venv"
  "$LAB_HOME/venv/bin/pip" install -q --no-cache-dir torch==2.16.0 torchvision==0.29.2 \
    --index-url https://download.pytorch.org/whl/cpu
  "$LAB_HOME/venv/bin/pip" install -q --no-cache-dir executorch==1.7.0 torchao==0.18.0 pydot
  echo "Python packages: ready"
}

install_sdk() {
  [ -f "$LAB_HOME/sdk/.ok" ] && return
  local zip="$LAB_HOME/qnn.zip"
  echo "QNN SDK: downloading 3 GB from Qualcomm"
  # Resume a partial file. If curl cannot resume, the checksum below decides.
  curl -fsSL --retry 5 --retry-all-errors -C - -o "$zip" "$URL" || echo "curl stopped, checking the file"
  echo "$SHA  $zip" | sha256sum -c - || { rm -f "$zip"; echo "Bad download, removed"; return 1; }
  # Keep only the x86 Linux files. This needs about 0.6 GB, not 7 GB.
  unzip -q -o "$zip" "qairt/$QNN/lib/x86_64-linux-clang/*" "qairt/$QNN/bin/x86_64-linux-clang/*" \
    "qairt/$QNN/LICENSE.pdf" "qairt/$QNN/*NOTICE*" "qairt/$QNN/sdk.yaml" -d "$LAB_HOME/sdk"
  rm "$zip"
  touch "$LAB_HOME/sdk/.ok"
  echo "QNN SDK: ready"
}

rm -f "$LAB_HOME/.ready"
line=". $PWD/env.sh"
grep -qxF "$line" "$HOME/.bashrc" 2>/dev/null || echo "$line" >> "$HOME/.bashrc"

install_python & py=$!
install_sdk & sdk=$!
fail=0; wait $py || fail=1; wait $sdk || fail=1
[ $fail = 0 ] || { echo "SETUP FAILED. Run: bash .devcontainer/setup.sh"; exit 1; }

touch "$LAB_HOME/.ready"
echo "READY. Open a new terminal, then: cd labs && python lab_a_lowering.py SM8650"
