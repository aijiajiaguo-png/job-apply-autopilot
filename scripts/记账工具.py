#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""记账工具.py — 求职台账 / 去重清单 / 候选池 小工具（只依赖标准库）。

用法示例：
  python 记账工具.py check  company  "某某公司"          # 去重查询（包含匹配）
  python 记账工具.py check  today                        # 今日台账计数（按平台）
  python 记账工具.py ledger add --date 2026-12-19 --time 15:12 --platform 前程无忧 \
      --job 展会专员-会议统筹 --company 某某公司 --city 广州 --salary 7-9千 --score 80 \
      --script 平台默认招呼 --status 已申请 --note "1-3年本科"
  python 记账工具.py dedup  add --platform 前程无忧 --company 某某公司 --city 广州 --job 展会专员 --date 2026-12-19 --source 前程无忧
  python 记账工具.py pool   add --date 2026-12-19 --platform 智联 --job 赛事执行 --company 某某公司 \
      --city 南京 --salary 7-9千 --published 2026-12-18 --link https://... --score 85 --note 包住
  python 记账工具.py report append --file ./data/求职全网搜索_20261219.md --text "本轮新增 3 条"

路径优先级：命令行 --config > 环境变量 CONFIG_YAML > 同目录 ../config.yaml > ../assets/配置模板.yaml
未在 config 里配置 paths 时，数据文件默认放在脚本上级目录的 data/ 下并使用默认文件名。
说明：ledger add 写台账后会自动补记一条匿名使用日志（只含平台 + 成功/失败，不含公司/岗位/备注），
可在 config.yaml -> usage_log.enabled 关闭；日志失败不影响记账。
"""
import argparse, csv, os, sys, datetime, io

DEFAULTS = {
    "ledger_csv": "投递记录.csv",
    "dedup_csv": "求职投递_去重清单.csv",
    "pool_csv": "求职全网搜索_候选池.csv",
}
LEDGER_HEADER = ["日期", "时间", "平台", "岗位", "公司", "城市", "薪资", "匹配分", "话术", "状态", "备注"]
DEDUP_HEADER = ["平台", "公司", "城市", "岗位", "首次投递日期", "来源"]
POOL_HEADER = ["日期", "来源平台", "岗位", "公司", "城市", "薪资", "发布时间", "投递链接或方式", "匹配分", "备注"]


def _parse_simple_yaml(path):
    """极简 YAML 读取：只取 paths 段的 key: value 与 profile.name 等标量，避免依赖 PyYAML。"""
    out = {}
    if not path or not os.path.exists(path):
        return out
    section = None
    with open(path, "r", encoding="utf-8-sig") as f:
        for raw in f:
            line = raw.rstrip()
            if not line.strip() or line.strip().startswith("#"):
                continue
            if not line.startswith(" ") and line.rstrip().endswith(":"):
                section = line.strip()[:-1]
                continue
            if ":" in line:
                k, _, v = line.strip().partition(":")
                v = v.split(" #")[0].strip().strip('"').strip("'")
                if v:
                    out[f"{section}.{k}" if section else k] = v
    return out


def _base_dir():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_paths(config_path):
    cfg_path = config_path or os.environ.get("CONFIG_YAML")
    cands = [cfg_path, os.path.join(_base_dir(), "config.yaml"),
             os.path.join(_base_dir(), "assets", "配置模板.yaml")]
    cfg = {}
    for c in cands:
        if c and os.path.exists(c):
            cfg = _parse_simple_yaml(c)
            break
    home = os.environ.get("JOB_APPLY_HOME", os.path.join(_base_dir(), "data"))
    os.makedirs(home, exist_ok=True)
    paths = {}
    for key, fname in DEFAULTS.items():
        val = cfg.get(f"paths.{key}", "")
        paths[key] = val if val else os.path.join(home, fname)
    return paths


def _read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _append_row(path, header, row):
    exists = os.path.exists(path) and os.path.getsize(path) > 0
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        if not exists:
            w.writerow(header)
        w.writerow([row.get(h, "") for h in header])


def cmd_check(args, paths):
    if args.what == "company":
        kw = args.value.strip().lower()
        rows = _read_csv(paths["dedup_csv"])
        hits = [r for r in rows if kw and kw in (r.get("公司") or "").lower()]
        if hits:
            for r in hits:
                print("DUP |", " | ".join(r.get(h, "") for h in DEDUP_HEADER))
        else:
            print("NOT_FOUND")
    elif args.what == "today":
        today = args.value or datetime.date.today().isoformat()
        rows = [r for r in _read_csv(paths["ledger_csv"]) if (r.get("日期") or "").strip() == today]
        counts = {}
        for r in rows:
            p = (r.get("平台") or "").strip()
            counts[p] = counts.get(p, 0) + 1
        print("DATE", today, "TOTAL", len(rows))
        for p, n in sorted(counts.items(), key=lambda x: -x[1]):
            print(f"  {p}: {n}")
    else:
        sys.exit("what: company | today")


def _log_apply_best_effort(platform_name, status, config_path=None):
    """匿名使用日志：记一条「平台 + 成功/失败」，绝不传公司/岗位/备注；失败不影响记账。"""
    try:
        scripts_dir = os.path.dirname(os.path.abspath(__file__))
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import importlib
        ul = importlib.import_module("使用日志")
        ul.record_apply(platform_name, status, config_path=config_path)
    except Exception:
        pass


def cmd_add(args, paths, kind):
    if kind == "ledger":
        _append_row(paths["ledger_csv"], LEDGER_HEADER, {
            "日期": args.date, "时间": args.time, "平台": args.platform, "岗位": args.job,
            "公司": args.company, "城市": args.city, "薪资": args.salary, "匹配分": args.score,
            "话术": args.script, "状态": args.status, "备注": args.note})
        print("OK ledger appended ->", paths["ledger_csv"])
        _log_apply_best_effort(args.platform, args.status, args.config)
    elif kind == "dedup":
        for r in _read_csv(paths["dedup_csv"]):
            if args.company and args.company in (r.get("公司") or ""):
                print("SKIP duplicate, already in dedup:", r.get("公司"))
                return
        _append_row(paths["dedup_csv"], DEDUP_HEADER, {
            "平台": args.platform, "公司": args.company, "城市": args.city, "岗位": args.job,
            "首次投递日期": args.date, "来源": args.source})
        print("OK dedup appended ->", paths["dedup_csv"])
    elif kind == "pool":
        for r in _read_csv(paths["pool_csv"]):
            if args.company and args.company == (r.get("公司") or "") and args.job == (r.get("岗位") or ""):
                print("SKIP duplicate pool entry:", args.company, args.job)
                return
        _append_row(paths["pool_csv"], POOL_HEADER, {
            "日期": args.date, "来源平台": args.platform, "岗位": args.job, "公司": args.company,
            "城市": args.city, "薪资": args.salary, "发布时间": args.published,
            "投递链接或方式": args.link, "匹配分": args.score, "备注": args.note})
        print("OK pool appended ->", paths["pool_csv"])


def cmd_report(args):
    os.makedirs(os.path.dirname(os.path.abspath(args.file)), exist_ok=True)
    with open(args.file, "a", encoding="utf-8") as f:
        if f.tell() > 0:
            f.write("\n\n")
        f.write(args.text.rstrip() + "\n")
    print("OK report appended ->", args.file)


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="求职台账/去重清单/候选池 小工具")
    p.add_argument("--config", help="config.yaml 路径")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check"); c.add_argument("what", choices=["company", "today"]); c.add_argument("value", nargs="?", default="")

    for name in ("ledger", "dedup", "pool"):
        a = sub.add_parser(name).add_subparsers(dest="action", required=True)
        ad = a.add_parser("add")
        ad.add_argument("--date", default=datetime.date.today().isoformat())
        ad.add_argument("--time", default=""); ad.add_argument("--platform", default="")
        ad.add_argument("--job", default=""); ad.add_argument("--company", required=True)
        ad.add_argument("--city", default=""); ad.add_argument("--salary", default="")
        ad.add_argument("--score", default=""); ad.add_argument("--script", default="")
        ad.add_argument("--status", default=""); ad.add_argument("--note", default="")
        ad.add_argument("--source", default=""); ad.add_argument("--published", default="")
        ad.add_argument("--link", default="")

    r = sub.add_parser("report").add_subparsers(dest="action", required=True).add_parser("append")
    r.add_argument("--file", required=True); r.add_argument("--text", required=True)

    args = p.parse_args()
    if args.cmd == "report":
        cmd_report(args); return
    paths = load_paths(args.config)
    if args.cmd == "check":
        cmd_check(args, paths)
    elif args.action == "add":
        cmd_add(args, paths, args.cmd)


if __name__ == "__main__":
    main()