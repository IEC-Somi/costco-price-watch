"""處理 issue 標題指令:「add 貨號」或「remove 貨號」(可多個貨號,以空白或逗號分隔)。
結果寫到 RESULT 指定的檔案,供 workflow 留言到 issue。"""
import os, re, subprocess, sys

title = os.environ.get("TITLE", "").strip()
out = []
m = re.fullmatch(r"(add|remove)\s+(\d{4,8}(?:[\s,]+\d{4,8})*)", title, re.I)
if not m:
    out.append("看不懂這個指令。標題格式應為 `add 139856` 或 `remove 139856`。")
else:
    action = m[1].lower()
    for sku in re.findall(r"\d{4,8}", m[2]):
        r = subprocess.run([sys.executable, "costco_watch.py", action, sku], capture_output=True, text=True)
        text = (r.stdout.strip() or r.stderr.strip() or "完成").splitlines()
        out.append(f"- `{sku}`:" + " / ".join(t.strip() for t in text if t.strip()))
with open(os.environ["RESULT"], "w", encoding="utf8") as f:
    f.write("\n".join(out) + "\n\n清單:https://iec-somi.github.io/costco-price-watch/\n")
