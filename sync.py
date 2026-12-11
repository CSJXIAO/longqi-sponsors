# -*- coding: utf-8 -*-
"""爱发电的订单 -> 一份 VRChat 名单（public/list.txt），地图里的赞助套件每 5 分钟来读一次。
由 GitHub 自动运行，不用管。只用 Python 自带的东西。日志是公开的，所以这里不打印任何人的名字和留言。"""
import hashlib, json, os, re, sys, time, unicodedata, urllib.error, urllib.request

API = os.environ.get("AFDIAN_API", "https://afdian.com/api/open/query-order")
USER, TOKEN = os.environ.get("AFDIAN_USER_ID", "").strip(), os.environ.get("AFDIAN_TOKEN", "").strip()


def site():
    """现在网上那份的网址：https://账号.github.io/仓库名/list.txt"""
    if os.environ.get("OLD_LIST"):
        return os.environ["OLD_LIST"].strip()
    owner, _, repo = os.environ.get("GITHUB_REPOSITORY", "").partition("/")
    if not repo:
        return ""
    host = owner.lower() + ".github.io"
    return "https://%s/list.txt" % host if repo.lower() == host else "https://%s/%s/list.txt" % (host, repo)


OLD = site()
HERE = os.path.dirname(os.path.abspath(__file__))


def stop(why):
    """停住，网上那份旧名单原样留着。定时跑的时候一天最多报两次错，免得 GitHub 每 10 分钟发一封邮件"""
    now = time.gmtime()
    loud = os.environ.get("GITHUB_EVENT_NAME") != "schedule" or (now.tm_hour % 12 == 0 and now.tm_min < 20)
    print(("::error::" if loud else "::warning::") + why)
    sys.exit(1 if loud else 0)


def lines(name):
    """一个文本文件里的名字：一行一个，# 开头的不算"""
    p = os.path.join(HERE, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8-sig") as f:
        return [x.strip() for x in f if x.strip() and not x.strip().startswith("#")]


def plain(name):
    """和地图里一样的比法：空格、大小写、全角括号不算区别"""
    for a, b in ((" ", ""), ("　", ""), ("\t", ""), ("（", "("), ("）", ")"), ("＿", "_")):
        name = name.replace(a, b)
    return name.lower()


def page(n):
    params, ts = json.dumps({"page": n}, separators=(",", ":")), int(time.time())
    sign = hashlib.md5(("%sparams%sts%duser_id%s" % (TOKEN, params, ts, USER)).encode("utf-8")).hexdigest()
    body = json.dumps({"user_id": USER, "params": params, "ts": ts, "sign": sign}).encode("utf-8")
    last = ""
    for wait in (0, 3, 10):
        time.sleep(wait)
        try:
            req = urllib.request.Request(API, body, {"Content-Type": "application/json", "User-Agent": "sponsor-list"})
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.loads(r.read().decode("utf-8"))
            if d.get("ec") == 200:
                return d["data"]
            last = "爱发电说：%s %s" % (d.get("ec"), d.get("em"))
            if d.get("ec") in (400004, 400005):
                stop("钥匙不对（%s）。到仓库的 Settings > Secrets and variables > Actions 里重新填 AFDIAN_USER_ID 和 AFDIAN_TOKEN。" % d.get("ec"))
        except (urllib.error.URLError, OSError, ValueError) as e:
            last = "连不上爱发电：%s" % type(e).__name__
    stop(last)


WHAT = r"(?:我?的?\s*(?:vrchat|vrc|vr\s*chat|游戏|steam)?\s*[-_]?\s*(?:里|内)?\s*的?\s*(?:名字|名称|名|昵称|用户名|玩家名|角色名|id|name|账号|帐号|username|user\s*name))"
LABEL = re.compile(WHAT + r"\s*(?:是|为|叫|=|:|-|—)\s*|^\s*" + WHAT + r"\s+|^\s*(?:vrchat|vrc)\s*(?:=|:|-|—|\s)\s*|^\s*我(?:是|叫)\s*", re.I)
HALF = {c: c - 0xFEE0 for c in range(0xFF01, 0xFF5F)}      # 全角字母和冒号，只在找“名字：”这种开头时当半角看
END = re.compile(r"[\n\r，,。；;！!？?、|/]|\s{2,}|\s+(?=(?:加油|谢谢|支持|感谢|辛苦|爱你|求|希望|喜欢|地图|来了|祝))")
QUOTES = "「」『』“”\"'‘’《》<>【】[]@~`*"


def name_of(remark):
    """留言里的 VRChat 名字；看不出来就给空"""
    text = unicodedata.normalize("NFC", remark or "").replace("　", " ").strip()
    if not text:
        return ""
    m = LABEL.search(text.translate(HALF))
    if m:
        rest = text[m.end():]
    else:
        rest = next((x for x in re.split(r"[\n\r]", text) if x.strip()), "")
    rest = rest.strip().strip(QUOTES).strip()
    name = END.split(rest, 1)[0].strip().strip(QUOTES).strip() if rest else ""
    # VRChat 的显示名最多 15 个字，地图里的旧名字可能长一点
    if not name or len(name) > 24:
        return ""
    return name


def published():
    """网上现在那份里有多少个赞助者，读不到就是 0"""
    if not OLD:
        return 0, ""
    try:
        with urllib.request.urlopen(urllib.request.Request(OLD, headers={"User-Agent": "sponsor-list", "Cache-Control": "no-cache"}), timeout=20) as r:
            text = r.read().decode("utf-8-sig")
    except (urllib.error.URLError, OSError, ValueError):
        return 0, ""
    if text.lstrip().startswith("<"):
        return 0, ""
    head = text.split("#朋友")[0]
    return len([x for x in head.splitlines() if x.strip() and not x.strip().startswith("#")]), text


def main():
    if not USER or not TOKEN:
        print("::notice::还没填钥匙，先等着：仓库的 Settings > Secrets and variables > Actions 里加 AFDIAN_USER_ID 和 AFDIAN_TOKEN。")
        return
    with open(os.path.join(HERE, "config.json"), encoding="utf-8-sig") as f:
        cfg = json.load(f)
    plans, least = set(cfg.get("plans") or []), float(cfg.get("min_amount") or 0)

    orders, n = [], 1
    while True:
        d = page(n)
        got = d.get("list") or []
        orders += got
        if not got or n >= int(d.get("total_page") or 1) or n >= 400:
            break
        n += 1

    def counts(o):
        if int(o.get("status") or 0) != 2:
            return False
        plan = o.get("plan_id") or ""
        if plan and plan in plans:
            return True
        paid = float(o.get("show_amount") or o.get("total_amount") or 0)
        # 没写方案编号：金额够就算；写了方案编号：只有“自选金额”按金额算，别的方案不算
        return paid >= least and (not plans or (not plan and least > 0))

    mine = sorted((o for o in orders if counts(o)), key=lambda o: str(o.get("out_trade_no")))
    hidden = {plain(x) for x in lines("hide.txt")}
    names, seen, unclear = [], set(), []
    for o in mine:
        name = name_of(o.get("remark"))
        if not name:
            unclear.append(str(o.get("out_trade_no"))[-6:])
            continue
        if plain(name) in seen or plain(name) in hidden:
            continue
        seen.add(plain(name))
        names.append(name)
    for name in lines("extra.txt"):
        if plain(name) not in seen and plain(name) not in hidden:
            seen.add(plain(name))
            names.append(name)
    friends = []
    for name in lines("friends.txt"):
        if plain(name) not in {plain(x) for x in friends}:
            friends.append(name)

    old, old_text = published()
    if old >= 4 and len(names) * 2 < old:
        stop("这次只读到 %d 个，网上那份有 %d 个，差太多，先不动旧名单。要是真的删了这么多，把仓库里 config.json 的 allow_shrink 改成 true 再跑一次。" % (len(names), old)) if not cfg.get("allow_shrink") else None

    text = "#赞助者\n" + "".join(x + "\n" for x in names) + "#朋友\n" + "".join(x + "\n" for x in friends)
    os.makedirs(os.path.join(HERE, "public"), exist_ok=True)
    with open(os.path.join(HERE, "public", "list.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    changed = text != old_text
    say = ["订单 %d 个，算数的 %d 个，名单上 %d 人，朋友 %d 人%s。" % (len(orders), len(mine), len(names), len(friends), "，有变化" if changed else "，没变化")]
    if unclear:
        say.append("留言里看不出名字的订单 %d 个，尾号：%s。到爱发电看一眼是谁，把名字加进 extra.txt。" % (len(unclear), "、".join(unclear)))
    if OLD:
        say.append("地图里填的名单网址：%s" % OLD)
    print("\n".join(say))
    for var, body in (("GITHUB_OUTPUT", "changed=%s\n" % ("true" if changed else "false")), ("GITHUB_STEP_SUMMARY", "\n\n".join(say) + "\n")):
        if os.environ.get(var):
            with open(os.environ[var], "a", encoding="utf-8") as f:
                f.write(body)


if __name__ == "__main__":
    main()
