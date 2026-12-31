# 開始練習

第一次開啟時，安裝程式會下載約 3 GB。終端機出現 `READY` 才算完成。

1. 開一個新的終端機（選單 Terminal → New Terminal）。
2. 執行：
   ```bash
   cd labs
   python lab_a_lowering.py SM8650
   python lab_b_runtime.py
   ```
3. 對照[教學網站](https://ngyihsin.github.io/executorch-qnn-lab/)的單元 2。

| 問題 | 做法 |
|---|---|
| 沒有出現 `READY` | 執行 `bash .devcontainer/setup.sh`。重複執行是安全的 |
| 找不到 `torch` | 執行 `. .devcontainer/env.sh` |
| 用完了 | 到 https://github.com/codespaces 停止或刪除 Codespace，避免用掉免費額度 |
