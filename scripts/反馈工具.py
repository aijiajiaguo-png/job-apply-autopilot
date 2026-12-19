#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""反馈工具.py — 用户问题反馈小工具（只依赖标准库）。

出问题时，Agent 或用户自己都可以跑它：
  - 把问题记录到本地 data/feedback/feedback_YYYYMMDD.md（默认）
  - 同时生成一条「预填好的 GitHub Issue」链接（在浏览器打开即可提交；需先在 config.yaml 填 feedback.repo_url）
  - 全程自动脱敏提醒：不收集手机号/邮箱/简历内容，只收集平台、环节、现象、报错信息

用法：
  python 反馈工具.py new --platform 智联招聘 --stage 投递 --symptom "点立即投递无反应" \
      --detail "列表第3条，JS click 和坐标点击都试了，按钮没变" --mode both
  python 反馈工具.py new --platform BOSS直聘 --stage 附件简历 --symptom "发送按钮点不动" --open
  python 反馈工具.py list
"""
import argparse, datetime, os, platform, sys, urllib.parse, webbrowser

SKILL_VERSION = "1.0.0"
DEFAULTS = {"repo_url": "", "mode": "both", "local_dir": ""}


def _base_dir():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _parse_simple_yaml(path):
    out, section = {}, None
    if not path or not os.path.exists(path):
        return out
    with open(path, "r", encoding="utf-8-sig") as f:
        for raw in f:
            line = raw.rstrip()
            if not line.strip() or line.strip().startswith("#"):
                continue
            if not line.startswith(" ") and line.rstrip().endswith(":"):
                section = line.strip()[:-1]
                continue
            if ":" in line and (line.startswith(" ") or section is None):
                k, _, v = line.strip().partition(":")
                v = v.split(" #")[0].strip().strip('"').strip("'")
                if v:
                    out[f"{section}.{k}" if section else k] = v
    return out


def load_feedback_cfg(config_path):
    cands = [config_path, os.environ.get("CONFIG_YAML"), os.path.join(_base_dir(), "config.yaml"),
             os.path.join(_base_dir(), "assets", "配置模板.yaml")]
    cfg = {}
    for c in cands:
        if c and os.path.exists(c):
            cfg = _parse_simple_yaml(c)
            break
    home = os.environ.get("JOB_APPLY_HOME", os.path.join(_base_dir(), "data"))
    out = dict(DEFAULTS)
    for k in DEFAULTS:
        v = cfg.get(f"feedback.{k}", "")
        if v:
            out[k] = v
    out["local_dir"] = out["local_dir"] or os.path.join(home, "feedback")
    return out


def env_info():
    return [
        f"- Skill 版本：{SKILL_VERSION}",
        f"- 运行环境：{platform.system()} {platform.release()}",
        f"- Python：{platform.python_version()}",
        f"- 时间：{datetime.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %z')}",
    ]


def build(args, extra_env=None):
    title = f"[反馈] {args.platform} · {args.stage}：{args.symptom}"[:120]
    lines = [
        f"## 问题反馈：{args.platform} · {args.stage}",
        "",
        f"- **平台**：{args.platform}",
        f"- **环节**：{args.stage}",
        f"- **现象**：{args.symptom}",
        "",
        "### 详细描述 / 复现步骤",
        args.detail.strip() if args.detail else "（未填写）",
        "",
        "### 期望结果",
        args.expect.strip() if args.expect else "（未填写）",
        "",
        "### 运行环境",
        *(env_info() + (extra_env or [])),
        "",
        "### 联系方式（可选）",
        (args.contact or "（未填写，可在 GitHub Issue 下留言）"),
        "",
        "---",
        "> 已确认以上内容不含手机号、邮箱、真实姓名、简历正文等隐私信息；如有请删除后再提交。",
    ]
    return title, "\n".join(lines)


def cmd_new(args, fcfg):
    mode = args.mode or fcfg["mode"] or "both"
    title, body = build(args)
    tag = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    local_file = None

    if mode in ("local", "both"):
        os.makedirs(fcfg["local_dir"], exist_ok=True)
        day = datetime.datetime.now().strftime("%Y%m%d")
        local_file = os.path.join(fcfg["local_dir"], f"feedback_{day}.md")
        new = not os.path.exists(local_file)
        with open(local_file, "a", encoding="utf-8") as f:
            if new:
                f.write(f"# 问题反馈记录 {day}\n")
            f.write(f"\n\n<!-- {tag} -->\n# {title}\n\n{body}\n")
        print(f"[local] 已记录到：{local_file}")

    if mode in ("github", "both"):
        repo = (fcfg.get("repo_url") or "").strip().rstrip("/")
        if not repo:
            print("[github] 未配置 feedback.repo_url（例：https://github.com/<you>/job-apply-autopilot），"
                  "已跳过生成 Issue 链接；可把上面的本地记录手动贴到项目 Issue 区。")
        else:
            url = (f"{repo}/issues/new?title={urllib.parse.quote(title)}"
                   f"&body={urllib.parse.quote(body)}&labels=feedback")
            print("[github] 提交 Issue（在浏览器打开并点 Submit）：")
            print(url)
            if args.open:
                try:
                    webbrowser.open(url)
                    print("[github] 已尝试在默认浏览器打开。")
                except Exception as e:  # noqa: BLE001
                    print(f"[github] 自动打开失败（{e}），请手动复制上面的链接。")


def cmd_list(args, fcfg):
    d = fcfg["local_dir"]
    if not os.path.isdir(d):
        print("暂无本地反馈记录：", d)
        return
    for name in sorted(os.listdir(d)):
        if name.startswith("feedback_") and name.endswith(".md"):
            print(os.path.join(d, name))


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    p = argparse.ArgumentParser(description="job-apply-autopilot 问题反馈工具")
    p.add_argument("--config", help="config.yaml 路径")
    sub = p.add_subparsers(dest="cmd", required=True)

    n = sub.add_parser("new", help="记录一条问题反馈（本地 + 生成 GitHub Issue 链接）")
    n.add_argument("--platform", required=True, help="平台，如 BOSS直聘 / 智联招聘 / 前程无忧 / 猎聘 / 58同城 / 其他")
    n.add_argument("--stage", required=True, help="环节，如 查消息 / 投递 / 附件简历 / 台账 / 全网搜岗 / 安装配置")
    n.add_argument("--symptom", required=True, help="一句话现象")
    n.add_argument("--detail", default="", help="详细描述 / 复现步骤 / 报错信息")
    n.add_argument("--expect", default="", help="期望结果")
    n.add_argument("--contact", default="", help="联系方式（可选，别填敏感信息）")
    n.add_argument("--mode", choices=["local", "github", "both"], default="", help="输出方式，默认读配置")
    n.add_argument("--open", action="store_true", help="生成 GitHub Issue 链接后自动在浏览器打开")

    sub.add_parser("list", help="列出本地反馈记录文件")
    args = p.parse_args()
    fcfg = load_feedback_cfg(args.config)
    if args.cmd == "new":
        cmd_new(args, fcfg)
    else:
        cmd_list(args, fcfg)


if __name__ == "__main__":
    main()