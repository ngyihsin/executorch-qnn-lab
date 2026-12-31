"""Build docs/index.html from content/. Needs: pip install markdown

Set EXECUTORCH_SRC to a v1.7.0 checkout to check that every source link exists.
"""
import html
import json
import os
import pathlib
import re

import markdown

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = "ngyihsin/executorch-qnn-lab"
SRC = "https://github.com/pytorch/executorch/blob/v1.7.0/"
CHECK = os.environ.get("EXECUTORCH_SRC")
labs = {p.name: p.read_text() for p in sorted((ROOT / "labs").glob("*.py"))}
quiz = json.loads((ROOT / "content/quiz.json").read_text())


def src(m):
    loc, label = m[1], m[2]
    path, _, line = loc.partition(":")
    full = path[2:] if path.startswith("//") else "backends/qualcomm/" + path
    if CHECK:
        f = pathlib.Path(CHECK, full)
        assert f.exists(), full
        if line:
            text = f.read_text().splitlines()[int(line) - 1]
            assert not label or label in text or full.endswith(".cpp"), (loc, label, text)
    short = path.lstrip("/").split("/")[-1] + (":" + line if line else "")
    text = f"{label.strip()}</code> <code class=loc>{short}" if label else short
    url = SRC + full + (f"#L{line}" if line else "")
    return f'<a class="src" href="{url}" target="_blank" rel="noopener"><code>{text}</code></a>'


def rec(m):
    text = (ROOT / f"content/recordings/{m[1]}.txt").read_text()
    lines = []
    for line in html.escape(text).splitlines():
        noise = re.match(r"\[(INFO|WARNING|ERROR)|W1231", line)
        lines.append(f'<span class="{"log" if noise else "res"}">{line or " "}</span>')
    return (f'<details class="rec"><summary>看真實輸出（{len(lines)} 行）</summary>'
            f'<pre tabindex="0">{"".join(lines)}</pre></details>')


def run(m):
    """A runnable lab: command, source tabs, output. app.js adds the editor."""
    cmd = html.escape(m[1])
    main = re.search(r"\w+\.py", m[1])[0]
    code = labs[main]
    names = [main] + [n for n in labs if re.search(rf"^from {n[:-3]} import", code, re.M)]
    return (f'<div class="lab" data-files="{" ".join(names)}"><div class="run"><span aria-hidden="true">$</span>'
            f'<input aria-label="指令" spellcheck="false" autocomplete="off" value="{cmd}">'
            f'<button type="button" class="go">▶ 執行</button><button type="button" class="stop" hidden>■ 停止</button>'
            f'<button type="button" class="copy">複製</button></div>'
            f'<details class="code" open><summary>原始碼（可以修改）</summary>'
            f'<pre>{html.escape(code)}</pre></details></div>')


def quiz_html(n):
    out = []
    for i, (q, opts, ans, why) in enumerate(quiz.get(n, [])):
        q = re.sub(r"`(.+?)`", r"<code>\1</code>", html.escape(q))
        why = re.sub(r"`(.+?)`", r"<code>\1</code>", html.escape(why))
        btns = "".join(f'<button type="button" data-i="{j}">{html.escape(o)}</button>' for j, o in enumerate(opts))
        out.append(f'<div class="q" data-a="{ans}"><p>{i + 1}. {q}</p><div class="opts">{btns}</div>'
                   f'<p class="why" role="status" hidden>{why}</p></div>')
    return f'<section class="quiz"><h2>測驗</h2>{"".join(out)}</section>' if out else ""


raw = (ROOT / "content/units.md").read_text()
parts = re.split(r"<!-- unit (\d+) \| (.+?) \| (.+?) -->\n", raw)[1:]
units = [parts[i:i + 4] for i in range(0, len(parts), 4)]
nav, body, last = "", "", None
for k, (n, group, title, text) in enumerate(units):
    text = re.sub(r"\{\{src (\S+?)(?: (.+?))?\}\}", src, text)
    text = re.sub(r"\{\{rec (\w+)\}\}", rec, text)
    text = re.sub(r"\{\{run (.+?)\}\}", run, text)
    text = re.sub(r"\{\{widget (\w+)\}\}", r'<div class="widget" data-widget="\1"></div>', text)
    page = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    page = page.replace("<table>", '<div class="tbl"><table>').replace("</table>", "</table></div>")
    if group != last:
        nav += f'<li class="grp">{group}</li>'
        last = group
    num = "" if n == "0" else f"<b>{n if n != '13' else '★'}</b>"
    nav += f'<li><a href="#u{n}" data-u="{n}">{num}<span>{title}</span></a></li>'
    prev = f'<a href="#u{units[k - 1][0]}">← {units[k - 1][2]}</a>' if k else "<span></span>"
    nxt = f'<a class="next" href="#u{units[k + 1][0]}">{units[k + 1][2]} →</a>' if k + 1 < len(units) else ""
    done = "" if n == "0" else '<label class="done"><input type="checkbox"> 我達到這個單元的標準</label>'
    head = "" if n in ("0", "13") else f'<p class="kick">單元 {n}</p>'
    body += (f'<article id="u{n}" data-u="{n}">{head}<h1>{title if n != "0" else "用瀏覽器學 ExecuTorch QNN 後端"}</h1>'
             f"{page}{quiz_html(n)}{done}<nav class=\"pn\">{prev}{nxt}</nav></article>")

page = (ROOT / "content/template.html").read_text()
page = page.replace("{{NAV}}", nav).replace("{{BODY}}", body).replace("{{REPO}}", REPO)
assert "{{" not in page, re.findall(r"\{\{.{0,40}", page)
page = page.replace("/*LABS*/", json.dumps(labs, ensure_ascii=False).replace("<", "\\u003c"))
(ROOT / "docs/index.html").write_text(page)
(ROOT / "docs/.nojekyll").touch()
print("built", len(units), "units,", len(page) // 1024, "KB")
