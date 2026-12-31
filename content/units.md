<!-- unit 0 | 開始 | 全貌 -->
這門課教你追蹤兩件事：

1. ExecuTorch（PyTorch 的裝置端執行工具）怎麼把 PyTorch 模型**轉換**（lower）成 Qualcomm NPU 程式。
2. 執行**推論**時，ExecuTorch 怎麼把工作交給 NPU。

你需要會 Python 和基本 C++。你不需要機器學習背景，也不需要手機。

## 怎麼使用這個網站

| 你想做什麼 | 在哪裡做 |
|---|---|
| 閱讀、看原始碼、操作互動圖、看真實輸出、做測驗 | 這個網站，不用安裝 |
| 修改程式，再按「執行」 | 從 Codespace 打開的同一個網站。Codespace 是 GitHub 提供的雲端 Linux |

1. 按「開啟 Codespace」，登入 GitHub。
2. 按「Create codespace」。
3. 等安裝完成。安裝程式會下載約 3 GB。
4. Codespace 會打開這個網站。如果沒有，請到 PORTS 分頁，按 8000 旁邊的地球圖示。
5. 確認網站上方顯示「● 可以執行」。
6. 在單元裡修改原始碼，按「▶ 執行」。

你也可以在 Codespace 的終端機執行。先看到 `QNN lab: READY`，再執行 `cd labs`。

> **費用：** GitHub 個人帳號每月有免費額度。用完後請到 [github.com/codespaces](https://github.com/codespaces) 停止或刪除 Codespace。

## 全貌

```
A. 轉換（電腦，事先編譯）
 PyTorch 模型
  │ torch.export
  ▼
 ATen 圖 ──── pass 第 1 段：轉換前
  ▼
 Edge 圖 ──── pass 第 2 段：轉成 Edge 圖時
  ▼
 分配器 ───── 逐一詢問：QNN 能做這個運算嗎？
  ▼
 每段子圖 ─── pass 第 3 段 → builder → QNN 編譯 → context binary
  ▼
 .pte ＝ CPU 運算 ＋ DelegateCall 指令 ＋ context binary

B. 推論（裝置，C++）
 載入 .pte → init：還原 context binary，取得運算圖
 執行     → CPU 運算由 ExecuTorch 執行
          → DelegateCall 由 QNN 後端執行 → graphExecute → NPU
 結束     → destroy
```

記住三件事：

1. **分配在電腦上就決定了。** 執行時不會臨時改用 CPU。
2. **離線編譯的 context binary 綁定晶片。** Flexible Context Binary 可以放入多種晶片，但也要事先指定。
3. **模擬器驗證結果，不驗證速度。**

## 名詞

| 名詞 | 意思 |
|---|---|
| NPU／Hexagon／HTP | Qualcomm 的神經網路處理器。Hexagon 是處理器名稱，HTP 是計算張量的部分 |
| QNN | Qualcomm 的 NPU 開發套件，也叫 Qualcomm AI Engine Direct |
| 張量 | 多維陣列 |
| 運算圖 | 模型的運算和資料流向 |
| 委派（delegate） | 把一段運算圖交給某個後端執行 |
| 分配器（partitioner） | 決定哪些運算交給 QNN |
| builder（也叫 node visitor） | 把一個 PyTorch 運算翻譯成 QNN 運算 |
| pass | 改寫運算圖的一個步驟 |
| context binary | QNN 編譯完成的 NPU 程式 |
| `.pte` | ExecuTorch 的模型檔，裡面包含 context binary |

<!-- unit 1 | 先備知識 | 匯出和委派的基礎 -->
`torch.export` 把 PyTorch 模型變成固定的運算圖。後端接著挑出自己能執行的部分。這個「交出去」的動作叫委派。

## 練習 1：匯出模型

{{run python lab1_export.py}}

{{rec lab1}}

`Branch` 匯出失敗，因為它的 `if` 取決於輸入值。運算圖只能記下一條路。`BranchFixed` 改用 `torch.where`，兩條路都留在圖裡，所以成功。

## 練習 2：比較兩種 CPU 執行方式

XNNPACK 是 CPU 加速後端。它和 QNN 使用同一套委派機制，所以適合先練習。

{{run python lab2_cpu.py}}

{{rec lab2}}

`portable` 沒有委派。`xnnpack` 有 1 段子圖。兩者的輸出都和 PyTorch 相同。

## 閱讀

- {{src //docs/source/intro-how-it-works.md}}
- {{src //docs/source/compiler-delegate-and-partitioner.md}}

**通過標準：** 你能說明分配器、後端、委派三者的關係。

<!-- unit 2 | A 轉換 | 入口和編譯選項 -->
轉換的入口是一個 Python 函式：`to_edge_transform_and_lower_to_qnn`。你給它模型、樣本輸入和編譯選項。

## 先看整個過程

這是 Lab A 的模型：`conv → relu → erf`。按「下一步」看它怎麼變成 NPU 程式。

{{widget lower}}

## 練習

{{run python lab_a_lowering.py SM8650}}

{{rec a}}

`conv` 和 `relu` 進入 NPU，`erf` 留在 CPU。

> 你會看到 `unexpected GraphHtpSettings option 66`。它沒有中斷任何練習，但原因還沒查明。

## 編譯選項

`generate_qnn_executorch_compiler_spec` 把晶片、後端、精度等設定存成 FlatBuffer（一種二進位資料格式）。格式定義在 {{src serialization/qc_compiler_spec.fbs}}。編譯和執行都會用到這份設定。

## 入口做的事

位置：{{src utils/utils.py:353}}

1. 匯出模型（如果還沒匯出）。
2. 執行第 1 段 pass。
3. 準備第 2 段 pass 和 `QnnPartitioner`。
4. 在 `QnnManagerContext` 內呼叫 ExecuTorch 的 `to_edge_transform_and_lower`。

**`QnnManager`** 是 C++ 物件，負責所有 QNN 呼叫。Python 透過 `PyQnnManagerAdaptor` 使用它。電腦編譯和手機執行共用同一個類別。

**通過標準：** 你能指出晶片型號從哪個參數進入，最後存到哪裡。

<!-- unit 3 | A 轉換 | 三段 pass -->
轉換過程有三段 pass。每段在不同的時機改寫運算圖。程式在 {{src _passes/qnn_pass_manager.py}}。

| 段 | 函式 | 時機 | 例子 |
|---|---|---|---|
| 1 | {{src _passes/qnn_pass_manager.py:535 transform_for_export_pipeline}} | 在 ATen 圖上 | 把 QNN 沒有的運算拆成較簡單的運算 |
| 2 | {{src _passes/qnn_pass_manager.py:416 get_to_edge_transform_passes}} | 轉成 Edge 圖時，在分配之前 | `AnnotateQuantAttrs` → `FoldQDQ`、`LayoutTransform` |
| 3 | {{src _passes/qnn_pass_manager.py:578 transform_for_preprocess_pipeline}} | 分配之後，每段子圖各一次 | `InsertIOQDQ`、`LayoutTransform`（再執行一次） |

## 三個重要的 pass

- **`AnnotateQuantAttrs`：** 把量化參數記到運算的 metadata。它必須在 `FoldQDQ` 之前執行。
- **`FoldQDQ`：** 移除圖中的量化和反量化節點，因為參數已經記下來了。
- **`LayoutTransform`：** 調整軸的順序。PyTorch 用 NCHW（批次、通道、高、寬），QNN 的卷積用 NHWC。

`LayoutTransform` 執行兩次。第 2 段只記下需要的軸順序。第 3 段才真正插入 `permute_copy`。所以編譯記錄多出兩個 `permute_copy`。

## 練習

在 Lab A 的輸出找出這四行：

```
Visiting: aten_permute_copy_default
Visiting: aten_convolution_default
Visiting: aten_relu_default
Visiting: aten_permute_copy_default_1
```

你的模型只有 `conv` 和 `relu`。前後兩個 `permute_copy` 是第 3 段 pass 加入的。

**通過標準：** 你能說明這兩個 `permute_copy` 為什麼出現，以及在哪一段加入。

<!-- unit 4 | A 轉換 | 分配器 -->
分配器逐一檢查每個運算，再把相連的可用運算組成子圖。

## 試試看

改變中間的運算，看 NPU 子圖怎麼分段。

{{widget partition}}

## 判斷順序

位置：{{src partition/qnn_partitioner.py:165 is_node_supported}}

1. 快速檢查：晶片架構、略過清單、資料型別、形狀是否取決於資料。
2. 有沒有對應的 builder？沒有就留在 CPU。
3. 呼叫 builder 的 `define_node`，產生 QNN 運算。
4. 呼叫 {{src runtime/QnnManager.cpp:597 IsNodeSupportedByBackend}}。它請 QNN 檢查這個運算的設定。

相連且支援的運算組成一段子圖，並標上 `delegation_tag`（{{src partition/qnn_partitioner.py:440 tag_nodes}}）。

## 練習

在 Lab A 的輸出找出這三行：

```
aten.erf.default | No node visitor, unsupported
aten.relu.default | True
aten.convolution.default | True
```

`erf` 在第 2 步被拒絕，因為它沒有 builder。

**通過標準：** 看到一個運算留在 CPU 時，你能說出它在哪一步被拒絕。

<!-- unit 5 | A 轉換 | builder -->
builder 把一個 PyTorch 運算翻譯成一個 QNN 運算。先讀 {{src builders/op_relu.py}}，再讀 {{src builders/op_avg_pool2d.py}}。

## builder 做三件事

1. `define_tensor`：描述輸入和輸出張量，包含形狀、型別和量化參數。
2. 建立 `PyQnnOpWrapper`，指定 QNN 運算名稱。
3. 接上張量和參數，例如池化大小。

這是 `relu` 的完整 builder：

```python
class MyRelu(NodeVisitor):
    target = ["aten.relu.default"]

    def define_node(self, node, nodes_to_wrappers):
        native = PyQnn.Qnn_TensorType_t.QNN_TENSOR_TYPE_NATIVE
        src = self.get_node(node.args[0])
        inp = self.define_tensor(src, node, self.get_tensor(src, node), native, nodes_to_wrappers)
        out = self.define_tensor(node, node, self.get_tensor(node, node), native, nodes_to_wrappers)
        op = PyQnn.PyQnnOpWrapper(node.name, QNN_OP_PACKAGE_NAME_QTI_AISW, OpRelu.op_name)
        op.AddInputTensors([inp])
        op.AddOutputTensors([out])
        return op
```

## 練習：移除 builder，再寫回來

{{run python lab_c_builder.py removed}}

{{rec c_removed}}

`relu` 回到 CPU，圖變成 2 段。

{{run python lab_c_builder.py mine}}

{{rec c_mine}}

圖恢復成 1 段。`MyRelu.define_node` 執行 2 次：第 1 次是分配器詢問能不能做，第 2 次是真正編譯。

這支練習只修改記憶體中的登記表，不改 ExecuTorch 的原始碼。

## 作業

1. 在上方的編輯器刪掉 `define_node` 的內容。
2. 不看答案重寫一次。
3. 用參數 `mine` 執行。

**通過標準：** 圖恢復成 1 段，輸出和 PyTorch 的差距小於 0.001。

<!-- unit 6 | A 轉換 | 編譯成 context binary -->
ExecuTorch 把每段子圖交給 QNN 編譯，再把結果放進 `.pte`。

位置：{{src qnn_preprocess.py}}。目前的流程進入 {{src qnn_preprocess.py:265 preprocess_multimethod}}。{{src qnn_preprocess.py:156 preprocess}} 是單一方法版本，比較短，適合先讀。

| 步驟 | 位置 |
|---|---|
| 1. 執行第 3 段 pass，逐一呼叫 builder | {{src qnn_preprocess.py:93 _build_op_wrappers}} |
| 2. 建立 QNN context | {{src runtime/backends/QnnContextCommon.cpp:135}} |
| 3. 加入張量和運算（`graphAddNode`），再最佳化（`graphFinalize`） | {{src runtime/QnnManager.cpp:720 Compile}} |
| 4. 取出 context binary | {{src runtime/backends/QnnContextCommon.cpp:176}} |
| 5. 加上 ExecuTorch 檔頭：magic number、signature、大小 | {{src runtime/backends/QnnCustomProtocol.h:47}} |

最後，ExecuTorch 在運算圖中用一個 `executorch_call_delegate` 取代整段子圖。存成 `.pte` 後，它變成 `DelegateCall` 指令。

## 練習：換晶片

{{run python lab_a_lowering.py SM8750}}

{{rec a8750}}

比較第 4 行的 `socModel`：

| 晶片 | socModel |
|---|---|
| SM8650 | 57 |
| SM8750 | 69 |

這些編號定義在 {{src serialization/qc_schema.py}}。

## 再深入

打開 `lab_a_out/lowered_module_0_SM8650.json`。這是 QNN 工具讀出的 binary 內容。

> **online prepare：** 以上是離線編譯，也是預設方式。`online_prepare=True` 改成只存運算圖描述（DLC），由裝置在載入時編譯。

**通過標準：** 你能從 `.pte` 的委派資料取出 context binary，並說出它適用的晶片和輸入輸出。

<!-- unit 7 | B 推論 | 載入 -->
載入時，QNN 後端還原 NPU 程式。程式只載入一次，之後可以執行很多次。

## 看完整的推論過程

按「下一步」，對照每一步的位置和真實記錄。

{{widget runtime}}

## 練習

先執行過 Lab A，再執行：

{{run python lab_b_runtime.py}}

{{rec b}}

`RESTORE MODE` 表示後端還原編譯好的程式。Lab A 編譯時顯示的是 `SAVE MODE`。

記錄中的 `expected magic number ... but get` 是 INFO，不是錯誤。

這次載入用了約 26 ms，單次執行約 3 ms。這是模擬器的時間，不代表手機。

**通過標準：** 你能說明為什麼載入只做一次，而且比單次執行慢。

<!-- unit 8 | B 推論 | 執行 -->
直譯器（逐一執行 `.pte` 指令的程式）讀到 `DelegateCall`，就呼叫 QNN 後端。

| 順序 | 做什麼 | 位置 |
|---|---|---|
| 1 | 直譯器讀到 `DelegateCall` 指令 | {{src //runtime/executor/method.cpp:1759}} |
| 2 | 進入 QNN 後端 | {{src runtime/QnnExecuTorchBackend.cpp:153 execute}} |
| 3 | 檢查輸入加輸出的數量是否正確 | {{src runtime/QnnExecuTorchBackend.cpp:176}} |
| 4 | 綁定記憶體：能共享就用 `RegisterMem`，否則用 `FillDataBuffer` 傳指標 | {{src runtime/QnnExecuTorchBackend.cpp:210}} |
| 5 | 呼叫 QNN `graphExecute` | {{src runtime/QnnManager.cpp:511}}、{{src runtime/backends/QnnGraphCommon.cpp:98}} |
| 6 | 收集效能資料 | {{src runtime/QnnManager.cpp:569 ProfileExecuteData}} |
| 7 | 回到直譯器，執行下一個指令，例如 CPU 的 `erf` | `method.cpp` |

## 記憶體

- **共享記憶體：** 預設關閉。你要同時做兩件事：開啟編譯選項 `shared_buffer`，而且 App 用 `QnnExecuTorchAllocCustomMem` 等方式配置可共享的記憶體。少了任何一項，後端就改用 `FillDataBuffer`。
- **`FillDataBuffer`：** 它只傳 CPU 指標，本身不複製資料。之後資料要跨到 NPU，由 QNN 處理，這時可能產生額外成本。

## 陷阱：重複執行時要重新放輸入

ExecuTorch 會重複使用記憶體。中間結果可能覆寫輸入。我們用 Lab A 的模型測試官方的 `qnn_executor_runner`，它只放一次輸入：

| 執行方式 | 和 PyTorch 的最大差距 |
|---|---|
| runner，`--iteration=1` | 0.0007 |
| runner，`--iteration=2` | **0.989** |
| Python，每次都放入輸入，連續 3 次 | 0.0007 |

所以：檢查答案時，讓 runner 只跑一次。寫 App 時，每次執行前都放入輸入。

## 練習

在 Lab B 的效能表找出 `DELEGATE_CALL` 和 `native_call_erf.out`。它們證明同一次推論同時用了 QNN 後端和 CPU。

> 標示 `(cycles)` 或 `(us)` 的列，欄位標題雖然寫 ms，但不要當成毫秒。

**通過標準：** 你能畫出一次 `Method::execute` 的流程，並標出 CPU 和 NPU 的交界。

<!-- unit 9 | B 推論 | 從 CPU 到 NPU -->
手機上的 CPU 和 NPU 是不同的處理器，所以需要跨處理器呼叫。FastRPC 是 Qualcomm 的跨處理器呼叫機制。

```
App 程序（Arm CPU）                          Hexagon NPU
qnn_executor_runner
 → QNN 後端 → libQnnHtp.so → Stub ──FastRPC──→ Skel → HTP 執行
```

| 元件 | 作用 | 例子（SM8650，架構 V75） |
|---|---|---|
| `libQnnHtp.so` | CPU 端的 QNN 函式庫 | 所有晶片共用 |
| Stub | CPU 端的代理 | `libQnnHtpV75Stub.so` |
| Skel | NPU 端的程式 | `libQnnHtpV75Skel.so` |

- `LD_LIBRARY_PATH` 讓 CPU 找到 Stub。
- `ADSP_LIBRARY_PATH` 讓 NPU 找到 Skel。

在 x86 模擬器上，`libQnnHtp.so` 直接在電腦 CPU 上模擬。它沒有 Stub、FastRPC 和 Skel。所以模擬器測不到這一段的問題。

> 這個單元根據官方文件寫成。我們沒有在手機上驗證。

**通過標準：** 手機出現 Skel 載入錯誤時，你知道先檢查架構版本和 `ADSP_LIBRARY_PATH`。

<!-- unit 10 | B 推論 | 在手機上驗證 -->
這個單元需要 Qualcomm 手機和自己編譯的 ExecuTorch。**我們還沒有驗證這些步驟。** 沒有手機可以先跳過。

1. 編譯 Android 版：`build.sh --release --skip_x86_64 --job_number 8`。
2. 用手機的晶片代號重新產生 `.pte`。
3. 傳送 `qnn_executor_runner`、`libqnn_executorch_backend.so`、`libQnnHtp.so`、`libQnnSystem.so`、對應架構的 Stub 和 Skel。
4. 設定 `LD_LIBRARY_PATH` 和 `ADSP_LIBRARY_PATH`。
5. 用 `--profile_level=2` 執行。
6. 用 Lab B 的方法讀取 `etdump.etdp`。

完整指令在 {{src //docs/source/backends-qualcomm.md}}。

<!-- unit 11 | C 實務 | 處理不支援的運算 -->
一個不支援的運算會把圖切成兩段。資料要多跨一次 CPU 和 NPU 的交界。

{{run python lab11_fallback.py erf}}

{{rec f_erf}}

{{run python lab11_fallback.py erf_tanh}}

{{rec f_erf_tanh}}

第二支用 `tanh(1.2x)` 近似 `erf`。圖恢復成 1 段，但輸出和原始模型最多差約 0.014。能不能接受，要由你的模型決定。

## 處理順序

| 順序 | 做法 | 代價 |
|---|---|---|
| 1 | 換成等效或近似的運算 | 近似會改變輸出 |
| 2 | 把運算移到模型頭尾 | 要修改模型 |
| 3 | 留在 CPU | 多跨一次交界 |
| 4 | 新增 builder | QNN 必須有對應的運算，而且你要維護程式 |

**通過標準：** 你能說明每種做法的代價。

<!-- unit 12 | C 實務 | 量化怎麼進入 QNN -->
量化用較少的位元存數字。NPU 計算整數比較快，但每個數字都有捨入誤差。

{{widget quant}}

## 流程

1. `prepare_pt2e` 插入觀察器。
2. 你用樣本資料校正，觀察器記下數值範圍。
3. `convert_pt2e` 插入量化節點。
4. 單元 3 的 pass 把參數記到 metadata。
5. builder 的 `define_tensor` 把參數交給 QNN。

## 練習

`8a8w` 表示啟動值（中間結果）和權重都用 8 位元。`16a8w` 表示啟動值用 16 位元。

{{run python lab12_quant.py 8a8w}}

{{rec q_8a8w}}

{{run python lab12_quant.py 16a8w}}

{{rec q_16a8w}}

SQNR 是訊號和誤差的比例，越大越好。

| 指標 | 8a8w | 16a8w | 用途 |
|---|---|---|---|
| A 量化損失：PyTorch 量化版對原始版 | 32.2 dB | 32.3 dB | 檢查校正和量化設定 |
| B 轉換誤差：模擬器對 PyTorch 量化版 | 42.0 dB | 77.9 dB | 檢查 QNN 轉換 |
| C 總誤差：模擬器對原始版 | 32.1 dB | 32.3 dB | 使用者實際看到的誤差 |

**判斷方法：** A 差就檢查量化。B 差就檢查轉換。不要只看 C。

## 真實案例（原因未明）

把輸入改成 32×32，池化大小改成 8：

{{run SIZE=32 POOL=8 python lab12_quant.py 8a8w}}

{{rec q_pool8}}

A 正常，但 B 只有 18.8 dB。在我們的單獨測試中，量化的 `AvgPool2d` 大小 2 和 7 正常，大小 4 和 8 的 B 很差。大小 8 改用 fp16 就正常。我們還不知道原因，也不知道手機上會不會發生。

**作業：** 用 A 和 B 說明問題在量化還是轉換。

<!-- unit 13 | C 實務 | 期末專題和除錯 -->
選一個小型影像模型，交出五項成果：

1. 轉換程式和委派報告，並說明每個 CPU 運算被拒絕的步驟。
2. context binary 的晶片、輸入和輸出。
3. 一張完整呼叫圖，從 `to_edge_transform_and_lower_to_qnn` 到 `graphExecute`，並附檔案和行號。
4. A、B、C 三個誤差指標。
5. 對一位同事講解，並回答：「如果換晶片，哪些步驟要重做？」

## 除錯索引

| 現象 | 單元 |
|---|---|
| 匯出失敗，訊息有 `data-dependent` | [1](#u1) |
| 運算留在 CPU | [4](#u4)、[5](#u5)、[11](#u11) |
| `Failed to generate Qnn context binary` | [6](#u6) |
| `Can't create context from binary. Error 5000` | [7](#u7)。先檢查 QNN 版本和晶片 |
| `the QNN context binary binds ... tensors` | [8](#u8)。重新匯出模型 |
| 第一次結果正確，重複執行後錯誤 | [8](#u8)。每次重新放入輸入 |
| Skel 載入錯誤 | [9](#u9) |
| 輸出不準 | [12](#u12) |

## 限制

- 我們沒有在真的 NPU 上執行過任何模型。
- 行號只適用 ExecuTorch v1.7.0。
- LLM 需要 KV cache（暫存先前計算的記憶體）和專用執行程式，不在這門課內。入口是 {{src //examples/qualcomm/oss_scripts/llama}}。
