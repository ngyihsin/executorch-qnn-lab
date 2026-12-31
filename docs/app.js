"use strict";
document.documentElement.classList.add("js");
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

/* Progress stays in this browser. */
let store = {};
try { store = JSON.parse(localStorage.getItem("qnn-lab") || "{}"); } catch { /* private mode */ }
const save = () => { try { localStorage.setItem("qnn-lab", JSON.stringify(store)); } catch { /* private mode */ } };
const boxes = $$(".done input");
function progress() {
  boxes.forEach(b => $(`#side a[data-u="${b.closest("article").dataset.u}"]`).classList.toggle("ok", b.checked));
  $("#prog").textContent = `完成 ${boxes.filter(b => b.checked).length}／${boxes.length}`;
}
boxes.forEach(b => {
  const u = b.closest("article").dataset.u;
  b.checked = !!store[u];
  b.addEventListener("change", () => { store[u] = b.checked; save(); progress(); });
});
progress();

/* One unit at a time. */
const menu = $("#menu"), side = $("#side");
const openMenu = on => { side.classList.toggle("open", on); menu.setAttribute("aria-expanded", on); };
menu.addEventListener("click", () => openMenu(!side.classList.contains("open")));
function route() {
  const id = /^#u\d+$/.test(location.hash) && $(location.hash) ? location.hash.slice(1) : "u0";
  $$("article").forEach(a => a.classList.toggle("on", a.id === id));
  $$("#side a[data-u]").forEach(a => a.dataset.u === id.slice(1) ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  document.title = $(`#${id} h1`).textContent + "｜ExecuTorch × QNN";
  openMenu(false);
  scrollTo(0, 0);
}
addEventListener("hashchange", route);
route();

$$("[data-copy]").forEach(b => b.addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(b.dataset.copy); b.textContent = "已複製"; }
  catch { b.textContent = "請手動複製"; }
  setTimeout(() => { b.textContent = "複製"; }, 1500);
}));

$$(".q").forEach(q => $$(".opts button", q).forEach(b => b.addEventListener("click", () => {
  const ok = b.dataset.i === q.dataset.a;
  $$(".opts button", q).forEach(x => x.classList.remove("wrong"));
  b.classList.add(ok ? "right" : "wrong");
  if (ok) { $(".why", q).hidden = false; $$(".opts button", q).forEach(x => { x.disabled = true; }); }
})));

/* Widgets */
const node = (t, c = "") => el("span", "n " + c, t);
function chain(items) {
  const f = el("div", "flow");
  items.forEach((x, i) => { if (i) f.append(el("i", "", "→")); f.append(x); });
  return f;
}
function group(kind, label, names) {
  const b = el("div", "box " + kind); b.append(el("small", "", label));
  names.forEach((n, i) => { if (i) b.append(el("i", "", "→")); b.append(typeof n === "string" ? node(n, kind) : n); });
  return b;
}
function stepper(root, steps, draw) {
  let i = 0;
  const view = el("div"), ctl = el("div", "ctl"), prev = el("button", "", "上一步"), next = el("button", "", "下一步"), pos = el("span");
  view.setAttribute("aria-live", "polite"); prev.type = next.type = "button";
  const show = () => {
    view.replaceChildren(...draw(steps[i], i));
    prev.disabled = i === 0; next.disabled = i === steps.length - 1;
    pos.textContent = `${i + 1}／${steps.length}`;
  };
  prev.onclick = () => { i--; show(); }; next.onclick = () => { i++; show(); };
  ctl.append(prev, next, pos); root.append(view, ctl); show();
}

const widgets = {
  lower(root) {
    const S = [
      ["1. PyTorch 模型", "這是一般的 Python 程式。它還沒有運算圖。", () => [node("conv"), node("relu"), node("erf")], "class Net(torch.nn.Module): ..."],
      ["2. ATen 圖", "torch.export 產生固定的運算圖。第 1 段 pass 在這張圖上執行。", () => [node("conv2d.default"), node("relu.default"), node("erf.default")], "1. ATen graph      : ['conv2d.default', 'relu.default', 'erf.default']"],
      ["3. 分配器做決定", "分配器逐一檢查。橘色交給 NPU，藍色留在 CPU。", () => [node("convolution", "npu"), node("relu", "npu"), node("erf", "cpu")], "aten.erf.default | No node visitor, unsupported\naten.relu.default | True\naten.convolution.default | True"],
      ["4. 第 3 段 pass", "LayoutTransform 在子圖前後插入 permute_copy（虛線），把 NCHW 換成 NHWC，再換回來。", () => [group("npu", "子圖", [node("permute_copy", "npu new"), "convolution", "relu", node("permute_copy", "npu new")]), node("erf", "cpu")], "Visiting: aten_permute_copy_default\nVisiting: aten_convolution_default\nVisiting: aten_relu_default\nVisiting: aten_permute_copy_default_1"],
      ["5. QNN 編譯", "builder 翻譯每個運算。QNN 把子圖編譯成一個 context binary，並綁定晶片。", () => [group("npu", "context binary", [node("53,504 bytes", "npu"), node("socModel 57", "npu")]), node("erf", "cpu")], "Caching: Caching is in SAVE MODE.\n4. Context binary  : socModel = 57"],
      ["6. 存成 .pte", "一個委派呼叫取代整段子圖。getitem 取出它的輸出，erf 接著在 CPU 執行。", () => [node("executorch_call_delegate", "npu"), node("getitem", "cpu"), node("erf", "cpu")], "2. After lowering  : ['executorch_call_delegate', 'getitem', 'aten.erf.default']\n5. Saved lab_a_out/net_SM8650.pte"],
    ];
    stepper(root, S, ([t, d, f, log]) => [el("h3", "", t), el("p", "", d), chain(f()), el("pre", "logline", log)]);
  },

  partition(root) {
    // Support values come from the real v1.7.0 partitioner (SM8650, fp16, input 1x8).
    const NPU = ["relu", "sigmoid", "tanh", "gelu", "softmax", "exp", "sin", "sinh", "atan"], CPU = ["erf", "erfc"];
    const ops = ["relu", "erf", "tanh"], view = el("div"), ctl = el("div", "ctl");
    view.setAttribute("aria-live", "polite");
    ops.forEach((v, i) => {
      const s = el("select"); s.setAttribute("aria-label", `第 ${i + 1} 個運算`);
      [...NPU, ...CPU].forEach(o => s.append(new Option(o, o, false, o === v)));
      s.onchange = () => { ops[i] = s.value; show(); }; ctl.append(s);
    });
    function show() {
      const seq = ["linear", ...ops.flatMap(o => [o, "linear"])], seg = [];
      seq.forEach(o => {
        const k = CPU.includes(o) ? "cpu" : "npu", last = seg.at(-1);
        if (last && last[0] === k) last[1].push(o); else seg.push([k, [o]]);
      });
      let n = 0;
      const boxes = seg.map(([k, a]) => group(k, k === "npu" ? `NPU 子圖 ${++n}` : "CPU", a));
      const cross = seg.length - 1;
      view.replaceChildren(chain(boxes), el("p", "", `NPU 子圖：${n} 段。中間跨 CPU／NPU 交界：${cross} 次。`),
        el("p", "", cross ? "每次跨交界，資料都要交接。把 CPU 運算換掉，就能合併子圖。" : "所有運算都在 NPU。這是最好的情況。"));
    }
    root.append(el("h3", "", "分配器模擬"), el("p", "", "模型固定是 linear → ? → linear → ? → linear → ? → linear。選三個運算："), ctl, view,
      el("p", "", "支援清單來自實際執行 v1.7.0 分配器的結果（SM8650、fp16、輸入 1×8）。其他晶片、型別或形狀可能不同。"));
    show();
  },

  runtime(root) {
    const S = [
      [1, "登記後端", "程式啟動時，QNN 後端登記名為 QnnBackend 的後端。", "runtime/QnnExecuTorchBackend.cpp", 481, "['QnnBackend', ..., 'XnnpackBackend', ...]"],
      [1, "init：拆掉檔頭", "載入方法時，直譯器對每個委派呼叫 init。後端先拆掉 ExecuTorch 檔頭。如果同一份 binary 已載入，後端直接沿用。", "runtime/QnnExecuTorchBackend.cpp", 38, "Deserializing processed data using QnnContextCustomProtocol"],
      [1, "InitBackend", "後端載入 QNN 函式庫，建立 backend 和 device。", "runtime/QnnManager.cpp", 328, "Creating new backend bundle.\ncreate QNN Logger with log_level 1"],
      [1, "InitContext：還原 NPU 程式", "QNN 從 context binary 還原程式，後端再取得運算圖。這一步不重新編譯。", "runtime/QnnManager.cpp", 340, "Initialize Qnn backend parameters for Qnn executorch backend type 2\nCaching: Caching is in RESTORE MODE."],
      [1, "AllocateTensor", "後端讀出輸入和輸出的描述，並建立對應的張量物件。載入到此完成。", "runtime/QnnManager.cpp", 437, "Method::init    25.56 ms"],
      [0, "DelegateCall", "推論開始。直譯器讀到 DelegateCall 指令，呼叫 QNN 後端。", "//runtime/executor/method.cpp", 1759, "Method::execute"],
      [1, "綁定記憶體", "後端檢查張量數量，再用 RegisterMem 或 FillDataBuffer 綁定輸入和輸出。", "runtime/QnnExecuTorchBackend.cpp", 153, "（這一步沒有記錄）"],
      [2, "graphExecute", "QNN 執行整張子圖。手機用 Hexagon NPU，這裡用 x86 模擬器。", "runtime/QnnManager.cpp", 511, "aten_convolution_default:OpId_23\naten_relu_default:OpId_26\nDELEGATE_CALL    2.56 ms"],
      [0, "CPU 執行 erf", "控制權回到直譯器。它在 CPU 執行下一個指令。", "//runtime/executor/method.cpp", 1723, "native_call_erf.out    0.19 ms"],
      [1, "destroy", "程式釋放方法時，後端釋放 context、device 和 backend。", "runtime/QnnExecuTorchBackend.cpp", 254, "Destroy Qnn context\nDestroy Qnn device\nDestroy Qnn backend"],
    ];
    stepper(root, S, ([lane, t, d, path, line, log], i) => {
      const L = el("div", "lane");
      ["ExecuTorch（CPU）", "QNN 後端（CPU）", "NPU／模擬器"].forEach((n, k) => L.append(el("div", k === lane ? "on" : "", n)));
      const full = path.startsWith("//") ? path.slice(2) : "backends/qualcomm/" + path;
      const a = el("a", "src"); a.href = `https://github.com/pytorch/executorch/blob/v1.7.0/${full}#L${line}`; a.target = "_blank"; a.rel = "noopener";
      a.append(el("code", "", `${path.split("/").pop()}:${line}`));
      const p = el("p"); p.append("原始碼：", a);
      return [el("p", "kick", i < 5 ? "載入（一次）" : i < 9 ? "執行（每次推論）" : "結束"), el("h3", "", t), L, el("p", "", d), p, el("pre", "logline", log)];
    });
  },

  quant(root) {
    const ctl = el("div", "ctl"), out = el("div", "tbl");
    const field = (label, v) => { const l = el("label", "", label + " "), x = el("input"); x.type = "number"; x.step = "any"; x.value = v; l.append(x); ctl.append(l); x.oninput = show; return x; };
    const val = field("實數", 1.2345), max = field("校正範圍 ±", 4);
    function show() {
      const x = val.valueAsNumber, m = max.valueAsNumber;
      if (!Number.isFinite(x) || !(m > 0)) { out.replaceChildren(el("p", "", "請輸入數字。範圍必須大於 0。")); return; }
      const t = el("table"), h = t.createTHead().insertRow();
      ["位元", "一格的大小", "存下的整數", "還原的實數", "誤差"].forEach(s => h.append(el("th", "", s)));
      const b = t.createTBody();
      [8, 16].forEach(bits => {
        const top = 2 ** (bits - 1) - 1, scale = m / top, q = Math.max(-top, Math.min(top, Math.round(x / scale))), y = q * scale, r = b.insertRow();
        [bits, scale.toPrecision(3), q, y.toFixed(5), Math.abs(y - x).toPrecision(2)].forEach(s => { r.insertCell().textContent = s; });
      });
      out.replaceChildren(t);
      if (Math.abs(x) > m) out.append(el("p", "", "實數超出校正範圍，所以被截斷。增加位元沒有幫助。你要重新校正。"));
    }
    root.append(el("h3", "", "量化計算器"), el("p", "", "改變實數，比較 8 位元和 16 位元。再把實數改成大於範圍的值。"), ctl, out,
      el("p", "", "這裡用對稱量化說明原理。QNN 的實際設定可能使用不對稱範圍。"));
    show();
  },
};
$$("[data-widget]").forEach(w => widgets[w.dataset.widget](w));
