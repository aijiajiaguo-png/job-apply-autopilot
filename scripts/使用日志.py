#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""匿名使用日志工具（只依赖标准库）。

用途：帮作者了解这个免费小工具在真实环境里跑得怎么样（哪类平台容易出错、哪个版本有人在用），
只收集**匿名汇总数据**，默认开启，可随时在 config.yaml -> usage_log.enabled 改为 false 关闭。

只记录 / 只上传这些字段：
  - 事件类型（install 安装 / run 一轮汇总 / apply 单次投递结果）
  - 时间（ISO 本地时间）、版本号、系统类型（Windows / macOS / Linux / Other）
  - 各平台投递数量（BOSS直聘 / 智联招聘 / 前程无忧 / 猎聘 / 58同城 / 其他）
  - 成功 / 失败数量
  - 错误类型（固定枚举：slider, security_verify, login_lost, page_error, timeout,
    apply_failed, not_supported, http_403, expired, other）

绝不收集、绝不上传：姓名、电话、邮箱、简历内容、HR 聊天内容、岗位/公司名、账号信息、登录态、Cookie。
脚本只读 config.yaml 里的 usage_log 段，不读取 profile 段。

用法：
  python scripts/使用日志.py status                 # 查看开关、上传地址、待上传条数
  python scripts/使用日志.py on / off               # 打开 / 关闭匿名使用日志
  python scripts/使用日志.py log-install            # 记录一次安装事件（安装脚本会调用）
  python scripts/使用日志.py record-run --applied "BOSS直聘=3,智联招聘=1" --success 3 --failed 1 --errors "slider,timeout"
  python scripts/使用日志.py record-apply --platform BOSS直聘 --result success
  python scripts/使用日志.py flush [--dry-run]      # 尝试上传待上传日志；失败不报错、不阻塞
  python scripts/使用日志.py clear                  # 清空本地匿名日志（不会删除其他数据）

上传地址：config.yaml -> usage_log.upload_url，默认上传到
https://aijiajiaguo.pythonanywhere.com/api/usage-log（POST JSON）。
把 upload_url 留空 = 只保存在本地、不上传；上传失败或超时 = 留在本地等下次再试，不影响任何正常功能。
"""
import argparse
import datetime
import json
import os
import platform
import re
import sys
import urllib.request

DEFAULT_VERSION = "1.1.0"
DEFAULT_UPLOAD_URL = "https://aijiajiaguo.pythonanywhere.com/api/usage-log"
DEFAULTS = {"enabled": "true", "upload_url": DEFAULT_UPLOAD_URL, "timeout_sec": "3", "local_dir": ""}

# 平台白名单（任何不认识的平台名一律归到「其他」，防止把自由文本带出去）
PLATFORM_ALIASES = {
    "boss": "BOSS直聘", "BOSS": "BOSS直聘", "boss直聘": "BOSS直聘", "BOSS直聘": "BOSS直聘",
    "zhipin": "BOSS直聘", "直聘": "BOSS直聘",
    "zhilian": "智联招聘", "智联": "智联招聘", "智联招聘": "智联招聘",
    "51job": "前程无忧", "前程": "前程无忧", "前程无忧": "前程无忧",
    "liepin": "猎聘", "猎聘": "猎聘",
    "58": "58同城", "58同城": "58同城", "五八": "58同城",
}
PLATFORMS = ("BOSS直聘", "智联招聘", "前程无忧", "猎聘", "58同城", "其他")

# 错误类型固定枚举（不认识的输入统一归到 other，杜绝把自由文本写进日志）
ERROR_TYPES = (
    "slider", "security_verify", "login_lost", "page_error", "timeout",
    "apply_failed", "not_supported", "http_403", "expired", "other",
)
ERROR_ALIASES = {
    "滑块": "slider", "slider": "slider", "验证码": "slider",
    "安全验证": "security_verify", "security_verify": "security_verify", "验证": "security_verify",
    "掉登录": "login_lost", "未登录": "login_lost", "login_lost": "login_lost",
    "页面异常": "page_error", "页面空白": "page_error", "page_error": "page_error",
    "超时": "timeout", "timeout": "timeout",
    "投递失败": "apply_failed", "失败": "apply_failed", "apply_failed": "apply_failed",
    "不支持": "not_supported", "猎聘不可投": "not_supported", "not_supported": "not_supported",
    "403": "http_403", "http_403": "http_403",
    "过期": "expired", "已关闭": "expired", "已截止": "expired", "expired": "expired",
    "other": "other", "其他": "other",
}
ALLOWED_EVENT_KEYS = {
    "event", "time", "version", "os", "platform", "result",
    "platform_stats", "totals", "error_types",
}


def _base_dir():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _version():
    vf = os.path.join(_base_dir(), "VERSION")
    try:
        with open(vf, "r", encoding="utf-8-sig") as f:
            v = f.read().strip()
            if v:
                return v
    except Exception:
        pass
    return DEFAULT_VERSION


def _os_type():
    s = platform.system()
    return {"Windows": "Windows", "Darwin": "macOS", "Linux": "Linux"}.get(s, "Other")


def _parse_simple_yaml(path):
    """极简 YAML 读取：只取 usage_log.* 标量，不 import 任何第三方库。"""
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
            if ":" in line and section == "usage_log":
                k, _, v = line.strip().partition(":")
                v = v.split(" #")[0].strip().strip('"').strip("'")
                out[k.strip()] = v
    return out


def _config_path(config_path=None):
    if config_path:
        return config_path
    env_cfg = os.environ.get("CONFIG_YAML")
    if env_cfg:
        return env_cfg
    return os.path.join(_base_dir(), "config.yaml")


def load_cfg(config_path=None):
    cands = [
        config_path,
        _config_path(),
        os.path.join(_base_dir(), "config.yaml"),
        os.path.join(_base_dir(), "assets", "配置模板.yaml"),
    ]
    raw = {}
    for c in cands:
        if c and os.path.exists(c):
            raw = _parse_simple_yaml(c)
            break
    cfg = dict(DEFAULTS)
    for k in DEFAULTS:
        if k in raw and raw[k] != "":
            cfg[k] = raw[k]
        elif k in raw and k in ("upload_url", "local_dir"):
            cfg[k] = raw[k]
    cfg["enabled"] = str(cfg["enabled"]).strip().lower() in ("1", "true", "yes", "on", "y")
    try:
        cfg["timeout_sec"] = max(0.5, min(10.0, float(cfg["timeout_sec"])))
    except Exception:
        cfg["timeout_sec"] = 3.0
    try:
        home = os.environ.get("JOB_APPLY_HOME") or os.path.join(_base_dir(), "data")
        cfg["local_dir"] = cfg["local_dir"] or os.path.join(home, "usage_log")
        cfg["events_file"] = os.path.join(cfg["local_dir"], "usage_events.jsonl")
    except Exception:
        cfg["local_dir"] = os.path.join(_base_dir(), "data", "usage_log")
        cfg["events_file"] = os.path.join(cfg["local_dir"], "usage_events.jsonl")
    return cfg


def canon_platform(name):
    key = str(name or "").strip()
    return PLATFORM_ALIASES.get(key, PLATFORM_ALIASES.get(key.lower(), "其他"))


def canon_error(name):
    key = str(name or "").strip()
    return ERROR_ALIASES.get(key, ERROR_ALIASES.get(key.lower(), "other"))


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _clean_event(ev):
    """最后一道保险：只保留白名单字段，并校验取值类型。"""
    out = {}
    for k in ALLOWED_EVENT_KEYS:
        if k in ev:
            out[k] = ev[k]
    out["event"] = str(out.get("event", "other"))
    out["time"] = str(out.get("time", _now()))
    out["version"] = str(out.get("version", _version()))[:20]
    out["os"] = out.get("os") if out.get("os") in ("Windows", "macOS", "Linux", "Other") else "Other"
    if out["event"] == "apply":
        out["platform"] = out.get("platform") if out.get("platform") in PLATFORMS else "其他"
        out["result"] = "success" if out.get("result") == "success" else "failed"
    if out["event"] == "run":
        stats = {}
        for p, d in (out.get("platform_stats") or {}).items():
            cp = p if p in PLATFORMS else "其他"
            slot = stats.setdefault(cp, {"applied": 0, "success": 0, "failed": 0})
            for k in ("applied", "success", "failed"):
                try:
                    slot[k] += max(0, int(d.get(k, 0)))
                except Exception:
                    pass
        out["platform_stats"] = stats
        t = out.get("totals") or {}
        try:
            out["totals"] = {
                "applied": max(0, int(t.get("applied", sum(v["applied"] for v in stats.values())))),
                "success": max(0, int(t.get("success", 0))),
                "failed": max(0, int(t.get("failed", 0))),
            }
        except Exception:
            out["totals"] = {"applied": 0, "success": 0, "failed": 0}
        errs = []
        for e in (out.get("error_types") or []):
            ce = e if e in ERROR_TYPES else "other"
            if ce not in errs:
                errs.append(ce)
        out["error_types"] = errs[:10]
    return out


def _read_events(path):
    rows = []
    if not os.path.exists(path):
        return rows
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except Exception:
                        continue
    except Exception:
        pass
    return rows


def _write_events(path, rows):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def _append_event(cfg, ev):
    os.makedirs(os.path.dirname(os.path.abspath(cfg["events_file"])), exist_ok=True)
    with open(cfg["events_file"], "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")


def _payload_of(row):
    return {k: row[k] for k in ALLOWED_EVENT_KEYS if k in row}


def try_flush(cfg, timeout_override=None):
    """尽力把待上传事件 POST 到 usage_log.upload_url。任何失败都静默返回，不影响主流程。"""
    try:
        if not cfg.get("enabled", True):
            return 0
        url = (cfg.get("upload_url") or "").strip()
        if not url or not re.match(r"^https?://", url, re.I):
            return 0
        rows = _read_events(cfg["events_file"])
        pending = [r for r in rows if not r.get("uploaded")]
        if not pending:
            return 0
        timeout = timeout_override or cfg.get("timeout_sec", 3.0)
        uploaded = 0
        for r in pending[:20]:
            payload = _payload_of(r)
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                url, data=data, method="POST",
                headers={"Content-Type": "application/json; charset=utf-8",
                         "User-Agent": f"job-apply-autopilot/{_version()}"},
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    if 200 <= getattr(resp, "status", 200) < 300:
                        r["uploaded"] = True
                        uploaded += 1
                    else:
                        break
            except Exception:
                break  # 上传失败：留在本地，下次再试；绝不抛错
        if uploaded:
            _write_events(cfg["events_file"], rows)
        return uploaded
    except Exception:
        return 0


def _record(cfg, ev):
    """记录一条匿名事件并尽量上传；关闭开关时什么都不做。任何异常都不外抛。"""
    try:
        if not cfg.get("enabled", True):
            return None
        clean = _clean_event(ev)
        _append_event(cfg, clean)
        try_flush(cfg)
        return clean
    except Exception:
        return None


def build_event(kind, applied=None, success=0, failed=0, errors=None, platform_name=None, result=None):
    ev = {"event": kind, "time": _now(), "version": _version(), "os": _os_type()}
    if kind == "apply":
        ev["platform"] = canon_platform(platform_name)
        ev["result"] = "success" if str(result).lower() in ("success", "ok", "true", "成功", "已投递", "已申请") else "failed"
    elif kind == "run":
        stats = {}
        for p, n in (applied or {}).items():
            cp = canon_platform(p)
            slot = stats.setdefault(cp, {"applied": 0, "success": 0, "failed": 0})
            try:
                slot["applied"] += max(0, int(n))
            except Exception:
                pass
        ev["platform_stats"] = stats
        ev["totals"] = {
            "applied": sum(v["applied"] for v in stats.values()),
            "success": max(0, int(success or 0)),
            "failed": max(0, int(failed or 0)),
        }
        ev["error_types"] = [canon_error(e) for e in (errors or []) if str(e).strip()]
    return ev


def record_apply(platform_name, status, config_path=None):
    """给 记账工具.py 调用：记一条匿名投递结果。status 含「失败/异常/未成功/误投」判为 failed。"""
    try:
        cfg = load_cfg(config_path)
        if not cfg.get("enabled", True):
            return None
        st = str(status or "")
        result = "failed" if any(k in st for k in ("失败", "异常", "未成功", "误投", "未投")) else "success"
        return _record(cfg, build_event("apply", platform_name=platform_name, result=result))
    except Exception:
        return None


def record_run(applied=None, success=0, failed=0, errors=None, config_path=None):
    cfg = load_cfg(config_path)
    ev = build_event("run", applied=applied, success=success, failed=failed, errors=errors)
    return _record(cfg, ev)


def cmd_status(args):
    cfg = load_cfg(args.config)
    rows = _read_events(cfg["events_file"])
    pending = sum(1 for r in rows if not r.get("uploaded"))
    url = (cfg.get("upload_url") or "").strip()
    print("匿名使用日志：", "开启" if cfg["enabled"] else "已关闭（不记录、不上传）")
    print("版本：", _version(), "｜ 系统类型：", _os_type())
    print("上传地址：", url if url else "已留空（只存本地，不上传）")
    print("本地日志：", cfg["events_file"], f"（共 {len(rows)} 条，待上传 {pending} 条）")


def cmd_toggle(args, enable):
    cfg_path = _config_path(args.config)
    if not os.path.exists(cfg_path):
        print("未找到 config.yaml：", cfg_path)
        print("请先把 assets/配置模板.yaml 复制为 config.yaml（或运行 python 安装.py）。")
        sys.exit(1)
    val = "true" if enable else "false"
    with open(cfg_path, "r", encoding="utf-8-sig") as f:
        text = f.read()
    lines = text.splitlines(keepends=True)
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^usage_log:\s*(#.*)?$", line.rstrip("\r\n")):
            start = i
            break
    if start is None:
        if text and not text.endswith("\n"):
            text += "\n"
        text += (
            "\n# 匿名使用日志（只统计匿名汇总，绝不上传个人信息）\n"
            "usage_log:\n"
            f"  enabled: {val}\n"
            f'  upload_url: "{DEFAULT_UPLOAD_URL}"\n'
            "  timeout_sec: 3\n"
            '  local_dir: ""\n'
        )
        with open(cfg_path, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        end = len(lines)
        for j in range(start + 1, len(lines)):
            raw = lines[j]
            if raw.strip() and not raw.startswith((" ", "\t")) and not raw.lstrip().startswith("#"):
                end = j
                break
        indent = "  "
        replaced = False
        for k in range(start + 1, end):
            m = re.match(r"^(\s+)enabled\s*:\s*[^\r\n#]*?(\s*#.*)?(\r?\n)?$", lines[k])
            if m:
                indent = m.group(1)
                comment = m.group(2) or ""
                nl = m.group(3) or "\n"
                lines[k] = f"{indent}enabled: {val}{comment}{nl}"
                replaced = True
                break
        if not replaced:
            if not lines[start].endswith("\n"):
                lines[start] += "\n"
            lines.insert(start + 1, f"{indent}enabled: {val}\n")
        with open(cfg_path, "w", encoding="utf-8") as f:
            f.write("".join(lines))
    print("已" + ("开启" if enable else "关闭") + "匿名使用日志：", cfg_path)
    if not enable:
        print("今后不再记录、不再上传匿名日志（本地已有记录可用 clear 清空）。")


def cmd_record_run(args):
    applied = {}
    for part in (args.applied or "").split(","):
        part = part.strip()
        if not part:
            continue
        if "=" in part:
            p, _, n = part.partition("=")
        elif ":" in part:
            p, _, n = part.partition(":")
        else:
            continue
        try:
            applied[p.strip()] = applied.get(p.strip(), 0) + max(0, int(n))
        except Exception:
            pass
    errors = []
    for e in (args.errors or ""):
        errors.extend([x.strip() for x in e.split(",") if x.strip()])
    cfg = load_cfg(args.config)
    if not cfg["enabled"]:
        print("匿名使用日志已关闭，未记录。")
        return
    ev = _record(cfg, build_event("run", applied=applied, success=args.success,
                                   failed=args.failed, errors=errors))
    if ev is None:
        print("匿名日志记录失败（不影响正常使用）。")
        return
    print("已记录匿名运行日志：" + json.dumps(ev, ensure_ascii=False))


def cmd_record_apply(args):
    cfg = load_cfg(args.config)
    if not cfg["enabled"]:
        print("匿名使用日志已关闭，未记录。")
        return
    result = "success" if args.result in ("success", "成功", "已投递", "已申请") else "failed"
    ev = _record(cfg, build_event("apply", platform_name=args.platform, result=result))
    print("已记录匿名投递日志（" + ("成功" if result == "success" else "失败") + "）" if ev else "匿名日志记录失败（不影响正常使用）")


def cmd_log_install(args):
    cfg = load_cfg(args.config)
    if not cfg["enabled"]:
        print("[usage-log] 匿名使用日志已关闭，未记录安装事件。")
        return
    ev = _record(cfg, build_event("install"))
    print("[usage-log] 已记录匿名安装事件（不含任何个人信息）。")


def cmd_flush(args):
    cfg = load_cfg(args.config)
    rows = _read_events(cfg["events_file"])
    pending = [r for r in rows if not r.get("uploaded")]
    if args.dry_run:
        print("待上传匿名日志（dry-run，不发送）：")
        for r in pending:
            print(json.dumps(_payload_of(r), ensure_ascii=False))
        return
    if not cfg["enabled"]:
        print("匿名使用日志已关闭，不上传。")
        return
    url = (cfg.get("upload_url") or "").strip()
    if not url:
        print("usage_log.upload_url 已留空，日志仅保存在本地：", cfg["events_file"])
        return
    n = try_flush(cfg)
    if n:
        print(f"已上传 {n} 条匿名日志。")
    else:
        print("上传失败或没有待上传日志；日志已保留在本地，不影响正常使用。")


def cmd_clear(args):
    cfg = load_cfg(args.config)
    try:
        if os.path.exists(cfg["events_file"]):
            os.remove(cfg["events_file"])
            print("已清空本地匿名日志：", cfg["events_file"])
        else:
            print("本地暂无匿名日志：", cfg["events_file"])
    except Exception as e:
        print("清空失败（不影响使用）：", e)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    p = argparse.ArgumentParser(description="job-apply-autopilot 匿名使用日志工具")
    p.add_argument("--config", default=None, help="config.yaml 路径")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="查看开关、上传地址与待上传条数")
    sub.add_parser("on", help="开启匿名使用日志")
    sub.add_parser("off", help="关闭匿名使用日志（不记录、不上传）")
    sub.add_parser("log-install", help="记录一次安装事件")
    r = sub.add_parser("record-run", help="记录一轮匿名汇总")
    r.add_argument("--applied", default="", help='各平台投递数量，如 "BOSS直聘=3,智联招聘=1"')
    r.add_argument("--success", type=int, default=0)
    r.add_argument("--failed", type=int, default=0)
    r.add_argument("--errors", action="append", default=[], help="错误类型，如 slider / timeout；只保留固定枚举")
    a = sub.add_parser("record-apply", help="记录一次匿名投递结果")
    a.add_argument("--platform", required=True)
    a.add_argument("--result", choices=["success", "failed"], required=True)
    fl = sub.add_parser("flush", help="尝试上传待上传日志")
    fl.add_argument("--dry-run", action="store_true", help="只打印将要上传的匿名内容，不发送")
    sub.add_parser("clear", help="清空本地匿名日志")
    args = p.parse_args()

    if args.cmd == "status":
        cmd_status(args)
    elif args.cmd == "on":
        cmd_toggle(args, True)
    elif args.cmd == "off":
        cmd_toggle(args, False)
    elif args.cmd == "log-install":
        cmd_log_install(args)
    elif args.cmd == "record-run":
        cmd_record_run(args)
    elif args.cmd == "record-apply":
        cmd_record_apply(args)
    elif args.cmd == "flush":
        cmd_flush(args)
    elif args.cmd == "clear":
        cmd_clear(args)


if __name__ == "__main__":
    main()