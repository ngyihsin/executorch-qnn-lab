# 開始練習

**最簡單的方式：** 安裝完成後，到 PORTS 分頁，按 8000 旁邊的地球圖示。網站上可以修改程式和按「執行」。

以下是終端機的方式。

第一次開啟時，安裝程式會下載約 3 GB。

1. 開一個新的終端機（選單 Terminal → New Terminal）。
2. 確認終端機顯示 `QNN lab: READY`。如果顯示 `not ready`，等幾分鐘再開一個新的終端機。
3. 執行：
   ```bash
   cd labs
   python lab_a_lowering.py SM8650
   python lab_b_runtime.py
   ```
4. 對照[教學網站](https://ngyihsin.github.io/executorch-qnn-lab/)的單元 2。

| 問題 | 做法 |
|---|---|
| 一直是 `not ready` | 執行 `bash .devcontainer/setup.sh`。重複執行是安全的 |
| 找不到 `torch` | 執行 `. .devcontainer/env.sh` |
| 網站沒有打開 | 執行 `server/serve.sh`，再到 PORTS 分頁打開 8000 |
| 用完了 | 到 https://github.com/codespaces 停止或刪除 Codespace，避免用掉免費額度 |
