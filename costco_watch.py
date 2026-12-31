#!/usr/bin/env python3
"""Costco 台灣 特價通知:輸入貨號加入觀察清單,價格下降時通知。

用法:
  python3 costco_watch.py add 139856 [--target 500]
  python3 costco_watch.py list
  python3 costco_watch.py remove 139856
  python3 costco_watch.py check        # 建議用 cron 定時執行

通知:降價時在 GitHub 儲存庫開 Issue(需要環境變數 GITHUB_TOKEN、GITHUB_REPOSITORY)。
  NOTIFY_USERS=帳號1,帳號2 指定要 @ 並指派的成員(預設為儲存庫擁有者)。
  同貨號已有未關閉的 issue 時改為留言。NOTIFY_ALWAYS=1 時不論有沒有降價都通知(試跑用)。在 GitHub Actions 內會自動帶入。
"""
import argparse, json, os, re, sys, urllib.request, urllib.error
from datetime import datetime
from pathlib import Path

DATA = Path(os.environ.get("WATCH_FILE", Path(__file__).with_name("watchlist.json")))
URL = "https://www.costco.com.tw/p/{}"
LABEL = "price-drop"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
LD = re.compile(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S)


def fetch(sku):
    req = urllib.request.Request(URL.format(sku), headers={"User-Agent": UA, "Accept-Language": "zh-TW"})
    with urllib.request.urlopen(req, timeout=30) as r:
        html = r.read().decode("utf8", "replace")
        final = r.geturl()
    for block in LD.findall(html):
        try:
            d = json.loads(block)
        except ValueError:
            continue
        if isinstance(d, dict) and str(d.get("@type", "")).lower() == "product" and str(d.get("sku")) == sku:
            o = d.get("offers") or {}
            if isinstance(o, list):
                o = o[0] if o else {}
            return {
                "name": d.get("name", sku),
                "price": float(o["price"]),
                "in_stock": "InStock" in str(o.get("availability", "")),
                "url": d.get("@id") or final,
            }
    raise RuntimeError(f"找不到貨號 {sku} 的商品資料(貨號錯誤或頁面改版)")


def load():
    return json.loads(DATA.read_text("utf8")) if DATA.exists() else {}


def save(w):
    DATA.write_text(json.dumps(w, ensure_ascii=False, indent=2) + "\n", "utf8")


def gh(method, path, payload=None):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}{path}",
        data=json.dumps(payload).encode() if payload is not None else None, method=method,
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "User-Agent": "costco-watch"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"null")


def notify(sku, title, body, url):
    """降價時開 GitHub Issue;同貨號已有未關閉的 issue 就留言。"""
    users = [u for u in re.split(r"[,\s]+", os.environ.get("NOTIFY_USERS") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "")
             if re.fullmatch(r"[A-Za-z0-9-]+", u)]
    text = " ".join(f"@{u}" for u in users) + (" " if users else "") + f"{body}\n\n{url}\n\n_{datetime.now():%Y-%m-%d %H:%M}_"
    print(f"[通知] {title}\n{text}")
    if not (os.environ.get("GITHUB_TOKEN") and os.environ.get("GITHUB_REPOSITORY")):
        print("(未設定 GITHUB_TOKEN / GITHUB_REPOSITORY,只印出不建立 issue)")
        return
    tag = f"[{sku}]"
    for issue in gh("GET", f"/issues?state=open&labels={LABEL}&per_page=100"):
        if issue["title"].startswith(tag) and "pull_request" not in issue:
            gh("POST", f"/issues/{issue['number']}/comments", {"body": text})
            return
    gh("POST", "/issues", {"title": f"{tag} {title}", "body": text, "labels": [LABEL]}
       | ({"assignees": users} if users else {}))


def fmt(p):
    return f"NT${p:,.0f}"


def cmd_add(a):
    w = load()
    info = fetch(a.sku)
    w[a.sku] = {"name": info["name"], "url": info["url"], "target": a.target,
                "last_price": info["price"], "highest": info["price"], "lowest": info["price"],
                "checked": datetime.now().isoformat(timespec="seconds")}
    save(w)
    print(f"已加入 {a.sku} {info['name']}\n目前價格 {fmt(info['price'])}" + (f",目標價 {fmt(a.target)}" if a.target else ""))


def cmd_list(_):
    for sku, i in load().items():
        t = f" 目標{fmt(i['target'])}" if i.get("target") else ""
        if i.get("last_price") is None:
            print(f"{sku}  (尚未檢查){t}"); continue
        print(f"{sku}  {fmt(i['last_price'])}{t}  最低{fmt(i['lowest'])} 最高{fmt(i['highest'])}  {i['name']}")


def cmd_remove(a):
    w = load()
    print("已移除" if w.pop(a.sku, None) else "不在清單中")
    save(w)


def cmd_check(_):
    w, rc = load(), 0
    for sku, i in w.items():
        try:
            n = fetch(sku)
        except (RuntimeError, urllib.error.URLError, KeyError, ValueError) as e:
            print(f"{sku} 檢查失敗: {e}", file=sys.stderr); rc = 1; continue
        old, new = i.get("last_price"), n["price"]
        if old is None:  # 從網頁介面新加入,尚無基準價
            i.update(name=n["name"], url=n["url"], last_price=new, lowest=new, highest=new,
                     checked=datetime.now().isoformat(timespec="seconds"))
            print(f"{sku} {n['name']}: 初始價格 {fmt(new)}")
            continue
        hit_target = i.get("target") and new <= i["target"] and old > i["target"]
        if new < old or hit_target:
            reason = "達到目標價" if hit_target else f"降價 {fmt(old - new)}"
            notify(sku, f"Costco 特價: {n['name']}", f"{reason}:{fmt(old)} → {fmt(new)}"
                   + ("" if n["in_stock"] else "(目前無庫存)"), n["url"])
        elif os.environ.get("NOTIFY_ALWAYS") == "1":  # 試跑:無降價也通知,用來確認通知長相
            notify(sku, f"[試跑] {n['name']}", f"目前價格 {fmt(new)}(上次 {fmt(old)}"
                   + (f",目標價 {fmt(i['target'])}" if i.get("target") else "") + ")", n["url"])
        else:
            print(f"{sku} {n['name']}: {fmt(new)} (無變動)" if new == old else f"{sku} 漲價 {fmt(old)} → {fmt(new)}")
        i.update(name=n["name"], last_price=new, lowest=min(i["lowest"], new),
                 highest=max(i["highest"], new), checked=datetime.now().isoformat(timespec="seconds"))
    save(w)
    return rc


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("add"); a.add_argument("sku"); a.add_argument("--target", type=float); a.set_defaults(f=cmd_add)
    s.add_parser("list").set_defaults(f=cmd_list)
    r = s.add_parser("remove"); r.add_argument("sku"); r.set_defaults(f=cmd_remove)
    s.add_parser("check").set_defaults(f=cmd_check)
    args = p.parse_args()
    if hasattr(args, "sku") and not re.fullmatch(r"\d{4,8}", args.sku):
        sys.exit("貨號應為數字")
    sys.exit(args.f(args) or 0)


if __name__ == "__main__":
    main()
