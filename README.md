# ExecuTorch × Qualcomm NPU 實作課

在瀏覽器裡學會兩件事：ExecuTorch 怎麼把 PyTorch 模型轉換成 Qualcomm NPU 程式，以及推論時怎麼把工作交給 NPU。

- **教學網站：** https://ngyihsin.github.io/executorch-qnn-lab/
- **練習環境：** [開啟 Codespace](https://codespaces.new/ngyihsin/executorch-qnn-lab)。看 [START.md](START.md)。

版本：ExecuTorch v1.7.0、QNN SDK 2.51.0.260929、x86 NPU 模擬器。

## 在網頁上執行程式

GitHub Pages 不能執行程式。`server/serve.sh` 提供同一個網站，加上「執行」按鈕。Codespace 會自動啟動它。

它會執行網頁送來的任何程式，所以只接受本機連線，並檢查權杖。**不要把 8000 埠設成 Public。**

## 限制

- 所有結果都來自 x86 模擬器。我們沒有在真的 NPU 上執行過。
- 這個專案不包含 QNN SDK。安裝程式從 Qualcomm 官網下載。使用前請看 SDK 內的 `LICENSE.pdf`。
- 這不是 Qualcomm 或 PyTorch 的官方專案。

## 修改網站

1. 修改 `content/` 或 `labs/` 的內容。
2. 執行 `python tools/build.py`。
3. 推送 `docs/`。GitHub Pages 會更新網站。
