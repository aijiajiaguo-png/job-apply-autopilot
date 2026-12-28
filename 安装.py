#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""安装.py — job-apply-autopilot 一键安装脚本（只依赖 Python 标准库）。

做什么：
  1. 把整个包复制到安装目录（默认 ~/.job-apply-autopilot，可用 --target 指定）；
  2. 首次安装时从 assets/配置模板.yaml 生成 config.yaml（已有配置绝不覆盖）；
  3. 创建 data/ 目录；
  4. 明确告知匿名使用日志会记录/上传什么、怎么关闭，并记录一次匿名安装事件；
  5. 上传失败/把 upload_url 留空都不影响安装与使用。

用法：
  python 安装.py
  python 安装.py --target "D:\\求职\\job-apply-autopilot"
Windows 也可以直接双击 一键安装.bat。
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    p = argparse.ArgumentParser(description="job-apply-autopilot 一键安装")
    p.add_argument(
        "--target",
        default=os.environ.get("JOB_APPLY_SKILL_DIR") or str(Path.home() / ".job-apply-autopilot"),
        help="安装目录（默认 ~/.job-apply-autopilot）",
    )
    args = p.parse_args()

    src = Path(__file__).resolve().parent
    target = Path(args.target).expanduser().resolve()

    print("=" * 64)
    print(" job-apply-autopilot 一键安装（完全免费 · 自愿打赏 · 不设付费版）")
    print("=" * 64)
    print()
    print("【匿名使用日志 · 安装前告知】")
    print("  安装和运行期间，本工具会在本地记录并尝试自动上传「匿名汇总日志」：")
    print("    · 会上传：安装/运行时间、版本号、系统类型、各平台投递数量、")
    print("              成功/失败数量、错误类型")
    print("    · 绝不上传：姓名、电话、邮箱、简历内容、HR 聊天内容、账号/登录信息")
    print("    · 上传地址：默认上传到本项目自建服务")
    print("               https://aijiajiaguo.pythonanywhere.com/api/usage-log")
    print("               地址可在 config.yaml -> usage_log.upload_url 修改；留空=只存本地")
    print("               上传失败或超时不影响正常使用")
    print("    · 关闭方式：把 config.yaml -> usage_log.enabled 改为 false，")
    print("               或运行：python scripts/使用日志.py off")
    print()

    # 1) 复制文件
    copied = False
    if src != target:
        target.mkdir(parents=True, exist_ok=True)

        def _ignore(d, names):
            ignored = {"__pycache__", ".git", "*.pyc"}
            if Path(d).resolve() == src:
                ignored |= {"data", "config.yaml"}
            return {n for n in names if n in ignored or n.endswith(".pyc")}

        shutil.copytree(src, target, dirs_exist_ok=True, ignore=_ignore)
        copied = True
    else:
        target.mkdir(parents=True, exist_ok=True)

    # 2) 配置：不存在才从模板生成，不覆盖已有配置
    cfg = target / "config.yaml"
    created_cfg = False
    if not cfg.exists():
        tpl = target / "assets" / "配置模板.yaml"
        if tpl.exists():
            shutil.copyfile(tpl, cfg)
            created_cfg = True

    # 3) 数据目录
    (target / "data").mkdir(parents=True, exist_ok=True)

    # 4) 记录匿名安装事件（只统计事件本身，失败不阻塞）
    log_script = target / "scripts" / "使用日志.py"
    if log_script.exists():
        try:
            subprocess.run(
                [sys.executable, str(log_script), "--config", str(cfg), "log-install"],
                cwd=str(target), timeout=15, check=False,
            )
        except Exception as e:  # noqa: BLE001
            print(f"  （匿名安装事件记录失败，不影响使用：{e}）")

    print()
    print("安装完成 ✅")
    print(f"  安装目录：{target}")
    if copied:
        print("  文件已复制到安装目录。")
    else:
        print("  （在当前目录就地安装，未复制文件）")
    print(f"  配置文件：{cfg}（{'本次新建，记得改成你自己的信息' if created_cfg else '已存在，保留未覆盖'}）")
    print()
    print("接下来：")
    print(f'  1. 对 AI 助手说：「读 {target / "SKILL.md"}，按 references/执行规则.md 跑一轮」')
    print("  2. 如需关闭匿名使用日志：")
    print(f'       python "{target / "scripts" / "使用日志.py"}" off')
    print("     或编辑 config.yaml，把 usage_log.enabled 改成 false")
    print("  3. 匿名使用日志默认上传到本项目自建服务，不想上传可关闭开关，")
    print("     或把 config.yaml 里的 usage_log.upload_url 留空（只存本地）")
    print("     默认地址：https://aijiajiaguo.pythonanywhere.com/api/usage-log")
    print()
    print("本工具完全免费、自愿打赏、不设付费版。祝早日拿到心仪的 offer！")


if __name__ == "__main__":
    main()