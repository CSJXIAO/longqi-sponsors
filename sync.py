# -*- coding: utf-8 -*-
"""爱发电的订单 -> 两份 VRChat 名单，地图里的赞助套件每 5 分钟来读一次：
public/list.txt（#赞助者 和 #朋友，格式一点没变）和 public/light.txt（#支持者，便宜的那一档）。
由 GitHub 自动运行，不用管。只用 Python 自带的东西。日志是公开的，所以这里不打印任何人的名字和留言。"""
import hashlib, json, os, re, sys, time, unicodedata, urllib.error, urllib.request

API = os.environ.get("AFDIAN_API", "https://afdian.com/api/open/query-order")
USER, TOKEN = os.environ.get("AFDIAN_USER_ID", "").strip(), os.environ.get("AFDIAN_TOKEN", "").strip()
JUST_PAID = re.sub(r"\D", "", os.environ.get("ORDER_TAIL", ""))[-6:]      # 付款通知叫醒的：刚付款那笔订单的尾号
AUTO = os.environ.get("GITHUB_EVENT_NAME") == "schedule" or os.environ.get("ORDER_TAIL", "").strip() == "auto"      # 到点自己跑的，没人在等


def site(file="list.txt"):
    """现在网上那份的网址：https://账号.github.io/仓库名/list.txt（file 写 light.txt 就是支持者那份）"""
    if file == "list.txt" and os.environ.get("OLD_LIST"):
        return os.environ["OLD_LIST"].strip()
    if file == "light.txt" and os.environ.get("OLD_LIGHT"):
        return os.environ["OLD_LIGHT"].strip()
    if file == "light.txt" and os.environ.get("OLD_LIST"):
        return os.environ["OLD_LIST"].strip().rsplit("/", 1)[0] + "/light.txt"
    owner, _, repo = os.environ.get("GITHUB_REPOSITORY", "").partition("/")
    if not repo:
        return ""
    host = owner.lower() + ".github.io"
    return "https://%s/%s" % (host, file) if repo.lower() == host else "https://%s/%s/%s" % (host, repo, file)


OLD = site()
OLD_LIGHT = site("light.txt")
HERE = os.path.dirname(os.path.abspath(__file__))


def stop(why):
    """停住，网上那份旧名单原样留着。定时跑的时候一天最多报两次错，免得 GitHub 每 10 分钟发一封邮件"""
    now = time.gmtime()
    loud = not AUTO or (now.tm_hour % 12 == 0 and now.tm_min < 20)
    print(("::error::" if loud else "::warning::") + why)
    sys.exit(1 if loud else 0)


SECTION = re.compile(r"[#＃]\s*(?:赞\s*助\s*者|朋\s*友|支\s*持\s*者)")


def unsafe(text):
    """不能把含控制符、换行或分段标志的输入截短为另一个昵称。"""
    return (
        not isinstance(text, str)
        or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in text)
        or "<" in text or ">" in text or "\uFFFD" in text
        or SECTION.search(text) is not None
    )


def utf16_units(text):
    """与 C# 的 string.Length 对齐，补充平面字符占两个单元。"""
    return len(text.encode("utf-16-le")) // 2


def plain(name):
    """授权只去掉字段两端空白。其余字符按原样逐个比较。"""
    if unsafe(name):
        return ""
    name = name.strip()
    return "" if name.startswith(("#", "＃")) or utf16_units(name) > 64 else name


def hidden_key(name):
    """旧版宽松比较仅用于人工隐藏。绝不以这个结果授予权限或合并昵称。"""
    name = unicodedata.normalize("NFC", name)
    for a, b in ((" ", ""), ("　", ""), ("\t", ""), ("（", "("), ("）", ")"), ("＿", "_")):
        name = name.replace(a, b)
    return name.lower()


def manual_rows(text):
    """只把 LF 和 CRLF 作为换行。人工名单里有无效字段时整次保留旧结果。"""
    result = []
    for row in text.replace("\r\n", "\n").split("\n"):
        if row.lstrip().startswith(("#", "＃")) and not SECTION.fullmatch(row.strip()):
            continue        # 说明文字（"# 朋友：有全部特效……" 也是），写不进名单；单独一行的分段标志才算写错
        if not row.strip() and not unsafe(row):
            continue
        value = plain(row)
        if not value:
            raise ValueError("人工名单中有无效字符或分段标志")
        result.append(value)
    return result


def lines(name):
    p = os.path.join(HERE, name)
    if not os.path.exists(p):
        return []
    try:
        with open(p, encoding="utf-8-sig", newline="") as f:
            return manual_rows(f.read())
    except ValueError:
        stop("人工名单中有无效字符或分段标志，请核对后再更新。本次保留旧名单。")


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
END = re.compile(r"[\n\r，,。；;！!？?、|/]|\s+(?=(?:加油|谢谢|支持|感谢|辛苦|爱你|求|希望|喜欢|地图|来了|祝))")
QUOTES = "「」『』“”\"'‘’《》<>【】[]@`*"
# 留言写的是“补差价”“升级”“补 15 元”这种话，不是名字
TOPUP = re.compile(r"(?:我?\s*(?:是|来|要|想)?\s*)(?:补\s*(?:差价?|档|齐|款|\d+)|升\s*[级档]|差价)(?:\s*(?:用|的|了|一下|升级|差价|赞助者?|支持者?|\d+|元|块钱?))*")


def name_of(remark):
    """留言里的 VRChat 名字；看不出来就给空"""
    if unsafe(remark):
        return ""
    text = remark.strip()
    if not text or text.startswith(("#", "＃")):
        return ""
    m = LABEL.search(text.translate(HALF))
    if m:
        rest = text[m.end():]
    else:
        rest = next((x for x in re.split(r"[\n\r]", text) if x.strip()), "")
    rest = rest.strip().strip(QUOTES).strip()
    name = END.split(rest, 1)[0].strip().strip(QUOTES).strip() if rest else ""
    # VRChat 的显示名最多 15 个字，地图里的旧名字可能长一点
    name = plain(name)
    if not name or len(name) > 24 or TOPUP.fullmatch(name):
        return ""
    return name


def published(url):
    """网上现在那份里有多少个名字，读不到就是 0（赞助者那份和支持者那份都用它）"""
    if not url:
        return 0, ""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "sponsor-list", "Cache-Control": "no-cache"}), timeout=20) as r:
            text = r.read().decode("utf-8-sig")
    except (urllib.error.URLError, OSError, ValueError):
        return 0, ""
    if text.lstrip().startswith("<"):
        return 0, ""
    head = text.split("#朋友")[0]
    return len([x for x in head.splitlines() if x.strip() and not x.strip().startswith("#")]), text


def amount(o):
    """订单金额（元）。读不出来就当 0"""
    try:
        return max(0.0, float(o.get("show_amount") or o.get("total_amount") or 0))
    except (TypeError, ValueError):
        return 0.0


def is_paid(o):
    try:
        return int(o.get("status") or 0) == 2
    except (TypeError, ValueError):
        return False


def is_goods(o):
    """卖东西的订单（这个页面还在卖 AE 工程文件）：不是赞助。product_type 不是 0 就是爱发电的“售卖”，sku_detail 里有东西也一样。"""
    return str(o.get("product_type") or "0").strip() not in ("", "0") or bool(o.get("sku_detail"))


def kind_of(o, plans, light_plans, light_least, upgrade_plans=()):
    """这个订单算不算赞助：不算 -> None；赞助者那档的方案 -> "full"；支持者那档的方案 -> "light"；补差价那档 -> "up"；自选金额 -> "free"。
    带方案编号的订单，只有编号写在 config.json 的 plans / light_plans / upgrade_plans 里才算，别的方案（AE 工程文件等）一律不算，plans 空着也一样。
    没有方案编号的是“自选金额”：不是卖东西的订单、金额够 light_min_amount 才算。"""
    if not is_paid(o):
        return None
    plan = str(o.get("plan_id") or "").strip()
    if plan:
        return "full" if plan in plans else "light" if plan in light_plans else "up" if plan in upgrade_plans else None
    if is_goods(o):
        return None
    return "free" if amount(o) >= light_least else None


def grade(mine, least, light_least, by_hand=()):
    """算数的订单 -> 谁是赞助者、谁是支持者。mine：[(订单, 种类)]，按订单号排好。
    写同一个名字的订单金额加在一起（换了爱发电账号付也加）：满 least 元是赞助者，满 light_least 元是支持者；
    赞助者那档的方案订单直接算赞助者，支持者那档的方案订单直接算支持者，不看金额。
    没写名字的订单：这个账号只写过一个名字的话，记在那个名字上；写过好几个或者一个都没写过，看不出是谁。
    补差价的订单（"up"）：写的名字以前付过，就加给它；对不上，而这个账号以前只给一个名字付过，就加给那个名字；
    再对不上，就按写的名字自己算（15 元够支持者）。by_hand：手动加进 extra-light.txt 的支持者，补差价时当成已经付过 light_least 元。
    返回 (full, light, unclear, odd)：full 和 light 是 {名字: 是第几个订单让他到这一档的}，
    unclear 是看不出名字的订单尾号，odd 是名字对不上、加给了原来那个名字的补差价订单尾号。"""
    rows, buyers = [], {}
    for i, (o, kind) in enumerate(mine):
        buyer = str(o.get("user_id") or o.get("user_private_id") or "") or "单:" + str(o.get("out_trade_no"))
        name = name_of(o.get("remark"))
        rows.append((i, o, kind, buyer, name))
        if name:
            seen = buyers.setdefault(buyer, {"all": set(), "paid": set()})
            seen["all"].add(name)
            if kind != "up":
                seen["paid"].add(name)
    paid = {name for _, _, kind, _, name in rows if name and kind != "up"}
    groups, lost, odd = {}, [], []
    for i, o, kind, buyer, name in rows:
        mine_too = buyers.get(buyer, {"all": set(), "paid": set()})
        if kind == "up" and name not in paid and name not in by_hand and len(mine_too["paid"]) == 1:
            if name:
                odd.append(str(o.get("out_trade_no"))[-6:])
            name = next(iter(mine_too["paid"]))
        if not name:
            if len(mine_too["all"]) != 1:
                lost.append(str(o.get("out_trade_no"))[-6:])
                continue
            name = next(iter(mine_too["all"]))
        groups.setdefault(name, []).append((i, o, kind))
    full, light = {}, {}
    for name, orders in groups.items():
        helped = name in by_hand and name not in paid and any(kind == "up" for _, _, kind in orders)
        total, full_at, light_at = light_least if helped else 0.0, None, None
        for i, o, kind in orders:
            total += amount(o)
            if full_at is None and (kind == "full" or total >= least):
                full_at = i
            if light_at is None and (kind == "light" or total >= light_least):
                light_at = i
        if full_at is not None:
            full[name] = full_at
        elif light_at is not None:
            light[name] = light_at
    return full, light, lost, odd


def roster(full, light, hidden_rows, extra, extra_light, friend_rows):
    """订单与补录精确去重。隐藏规则两份名单都管，朋友由人工单独指定。
    名字同时在赞助者和支持者里，只留在赞助者里。名单里的顺序：先到的订单在前，手动补的（extra.txt、extra-light.txt）在后。"""
    hidden = {hidden_key(x) for x in hidden_rows}

    def shown(name):
        # 老版留言解析器会剥掉首尾的半角波浪号，旧的隐藏记录可能没有它。
        return hidden_key(name) not in hidden and hidden_key(name.strip("~")) not in hidden

    names = [n for n, _ in sorted(full.items(), key=lambda kv: kv[1]) if shown(n)]
    seen = set(names)
    for value in extra:
        name = plain(value)
        if name and name not in seen and hidden_key(name) not in hidden:
            seen.add(name)
            names.append(name)
    softer = [n for n, _ in sorted(light.items(), key=lambda kv: kv[1]) if shown(n) and n not in seen]
    softer_seen = set(softer)
    for value in extra_light:
        name = plain(value)
        if name and name not in seen and name not in softer_seen and hidden_key(name) not in hidden:
            softer_seen.add(name)
            softer.append(name)
    friends, known = [], set()
    for value in friend_rows:
        name = plain(value)
        if name and name not in known:
            known.add(name)
            friends.append(name)
    return names, softer, friends


def roster_text(names, friends):
    """只在这里写分段标志。每一项必须是已经核对过的单行昵称。"""
    for group in (names, friends):
        if any(not x or plain(x) != x for x in group):
            raise ValueError("名单条目不符合单行昵称格式")
    if len(names) + len(friends) > 4093:  # 两个标题和末尾换行在 Split('\n') 中也占行
        raise ValueError("名单行数超过客户端上限")
    text = "#赞助者\n" + "".join(x + "\n" for x in names) + "#朋友\n" + "".join(x + "\n" for x in friends)
    if utf16_units(text) > 131072:
        raise ValueError("名单长度超过客户端上限")
    return text


def light_text(names):
    """支持者那份：第一行 #支持者，然后一行一个名字，没有别的。限制和另一份一样。"""
    if any(not x or plain(x) != x for x in names):
        raise ValueError("名单条目不符合单行昵称格式")
    if len(names) > 4093:
        raise ValueError("名单行数超过客户端上限")
    text = "#支持者\n" + "".join(x + "\n" for x in names)
    if utf16_units(text) > 131072:
        raise ValueError("名单长度超过客户端上限")
    return text


def config():
    """config.json。缺的项用最保守的默认值：25 元、10 元、没有登记任何方案（带方案编号的订单一律不算）。"""
    try:
        with open(os.path.join(HERE, "config.json"), encoding="utf-8-sig") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        stop("读不了 config.json（格式不对？）。本次保留旧名单。")
    if not isinstance(cfg, dict):
        stop("config.json 的最外层要是一对大括号。本次保留旧名单。")

    def ids(key):
        value = cfg.get(key) or []
        if not isinstance(value, list) or any(not isinstance(x, str) for x in value):
            stop("config.json 里的 %s 要写成 [\"方案编号\", ...] 的样子。本次保留旧名单。" % key)
        return {x.strip() for x in value if x.strip()}

    def money(key, default):
        value = cfg.get(key)
        if value is None or value == "":
            return default
        try:
            value = float(value)
        except (TypeError, ValueError):
            stop("config.json 里的 %s 不是数字。本次保留旧名单。" % key)
        if not value > 0:
            stop("config.json 里的 %s 要大于 0。本次保留旧名单。" % key)
        return value

    plans, light_plans, upgrade_plans = ids("plans"), ids("light_plans"), ids("upgrade_plans")
    least, light_least = money("min_amount", 25.0), money("light_min_amount", 10.0)
    if plans & light_plans or plans & upgrade_plans or light_plans & upgrade_plans:
        stop("config.json 里同一个方案编号写在了两处（plans、light_plans、upgrade_plans），只能留一处。本次保留旧名单。")
    if light_least > least:
        stop("config.json 里 light_min_amount 不能比 min_amount 大。本次保留旧名单。")
    return cfg, plans, light_plans, upgrade_plans, least, light_least


def main():
    if not USER or not TOKEN:
        print("::notice::还没填钥匙，先等着：仓库的 Settings > Secrets and variables > Actions 里加 AFDIAN_USER_ID 和 AFDIAN_TOKEN。")
        return
    cfg, plans, light_plans, upgrade_plans, least, light_least = config()

    # 付款通知来得比订单列表快的时候，等那笔订单出现（最多等 20 秒左右，等不到就照常更新，下一次再补）
    for wait in (2, 3, 5, 8):
        if not JUST_PAID or any(str(o.get("out_trade_no") or "").endswith(JUST_PAID) for o in page(1).get("list") or []):
            break
        time.sleep(wait)

    orders, n = [], 1
    while True:
        d = page(n)
        got = d.get("list") or []
        orders += got
        if not got or n >= int(d.get("total_page") or 1) or n >= 400:
            break
        n += 1

    kinds = [(o, kind_of(o, plans, light_plans, light_least, upgrade_plans)) for o in orders]
    mine = sorted(((o, k) for o, k in kinds if k), key=lambda p: str(p[0].get("out_trade_no")))
    by_hand = lines("extra-light.txt")
    full, light, unclear, odd = grade(mine, least, light_least, set(by_hand))
    names, light_names, friends = roster(full, light, lines("hide.txt"), lines("extra.txt"), by_hand, lines("friends.txt"))

    # 付过款、带方案编号、但编号没登记的订单：不算（可能是 AE 工程文件），只把编号告诉你，万一是赞助方案就去 config.json 里补上
    others = {}
    for o in orders:
        plan = str(o.get("plan_id") or "").strip()
        if is_paid(o) and plan and plan not in plans and plan not in light_plans and plan not in upgrade_plans:
            others[plan] = others.get(plan, 0) + 1

    old, old_text = published(OLD)
    old_light, old_light_text = published(OLD_LIGHT)
    if not cfg.get("allow_shrink"):
        if old >= 4 and len(names) * 2 < old:
            stop("这次只读到 %d 个，网上那份有 %d 个，差太多，先不动旧名单。要是真的删了这么多，把仓库里 config.json 的 allow_shrink 改成 true 再跑一次。" % (len(names), old))
        if old_light >= 4 and len(light_names) * 2 < old_light:
            stop("支持者这份这次只读到 %d 个，网上那份有 %d 个，差太多，先不动旧名单。要是真的删了这么多（比如一次升级了好几个人），把仓库里 config.json 的 allow_shrink 改成 true 再跑一次。" % (len(light_names), old_light))

    if not plans and not light_plans and others and old > len(names) and not cfg.get("allow_shrink"):
        stop("config.json 里的 plans 和 light_plans 还是空的，带方案编号的订单这次一个都没算，可网上那份有 %d 个名字。先把赞助方案的编号填进去（README 里有怎么找），再跑一次，旧名单先不动。" % old)

    try:
        text, light_file = roster_text(names, friends), light_text(light_names)
    except ValueError:
        stop("名单包含无效昵称或超出地图读取上限，本次保留旧名单。")
    os.makedirs(os.path.join(HERE, "public"), exist_ok=True)
    for file, body in (("list.txt", text), ("light.txt", light_file)):
        with open(os.path.join(HERE, "public", file), "w", encoding="utf-8", newline="\n") as f:
            f.write(body)
    changed = text != old_text or light_file != old_light_text
    say = ["订单 %d 个，算数的 %d 个，赞助者 %d 人，支持者 %d 人，朋友 %d 人%s。" % (len(orders), len(mine), len(names), len(light_names), len(friends), "，有变化" if changed else "，没变化")]
    if unclear:
        say.append("留言里看不出名字的订单 %d 个，尾号：%s。到爱发电看一眼是谁，把名字加进 extra.txt（赞助者）或 extra-light.txt（支持者）。" % (len(unclear), "、".join(unclear)))
    if odd:
        say.append("补差价的订单里，名字和以前写的对不上的 %d 个，已经加给这个账号以前写的那个名字，尾号：%s。要是他改了名字，把新名字加进 extra.txt。" % (len(odd), "、".join(odd)))
    if not plans and not light_plans:
        say.append("config.json 里的 plans 和 light_plans 还是空的：带方案编号的订单一律不算，只算“自选金额”的订单。要让赞助方案的订单进名单，把方案编号填进去（README 里有怎么找）。")
    if others:
        say.append("已付款但方案编号没登记的订单 %d 个，不算赞助（AE 工程文件等）。方案编号：%s。要是其中有赞助方案，把编号填进 config.json。" % (sum(others.values()), "、".join("%s×%d" % (p[:8], c) for p, c in sorted(others.items())[:8])))
    if OLD:
        say.append("地图里填的名单网址：%s；支持者名单网址：%s" % (OLD, OLD_LIGHT))
    print("\n".join(say))
    for var, body in (("GITHUB_OUTPUT", "changed=%s\n" % ("true" if changed else "false")), ("GITHUB_STEP_SUMMARY", "\n\n".join(say) + "\n")):
        if os.environ.get(var):
            with open(os.environ[var], "a", encoding="utf-8") as f:
                f.write(body)


if __name__ == "__main__":
    main()
