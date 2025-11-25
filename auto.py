#!/usr/bin/env python3
import subprocess
import re
import sys
from datetime import datetime

# ============================================================
# 通用执行器（始终 UTF-8，不会再出现字符集崩溃）
# ============================================================
def run(cmd, allow_fail=False):
    print(f"> {cmd}")
    p = subprocess.Popen(cmd, shell=True,
                         stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE,
                         text=True,
                         encoding="utf-8")
    out, err = p.communicate()
    if p.returncode != 0 and not allow_fail:
        print("命令失败，返回码", p.returncode, "，错误信息:")
        print(err.strip())
        raise RuntimeError(f"Command failed: {cmd}")

    return out.strip()

# ============================================================
# 自动识别仓库地址 → owner/repo
# 支持 https://github.com/x/y.git 或 git@github.com:x/y.git
# ============================================================
def get_repo_full_name():
    url = run("git remote get-url origin")
    m = re.search(r"(?:github\.com[:/])([a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+)(?:\.git)?$", url)
    if not m:
        raise RuntimeError(f"无法解析 GitHub 仓库地址: {url}")
    return m.group(1)  # 不会包含 .git

# ============================================================
# 自动检测基础分支（优先 main，没有则 master）
# ============================================================
def detect_base_branch():
    branches = run("git branch -av")
    if "main" in branches:
        return "main"
    if "master" in branches:
        return "master"
    raise RuntimeError("无法检测基础分支（main/master 均不存在）")

# ============================================================
# 解析下一个 t 分支
# ============================================================
def get_next_t_branch():
    out = run("git branch -av")
    numbers = []

    for line in out.splitlines():
        m = re.search(r"\bt(\d{2})\b", line)
        if m:
            numbers.append(int(m.group(1)))

    if numbers:
        n = max(numbers) + 1
    else:
        n = 1

    if n > 99:
        raise RuntimeError("t 分支编号已超过 t99")

    return f"t{n:02d}"

# ============================================================
# 主流程
# 参数：
#   sys.argv[1] = PR Title（必填）
#   sys.argv[2] = commit/body（可选，不填则默认 add feature）
# ============================================================
def main():
    if len(sys.argv) < 2:
        print("用法: python auto.py \"PR Title\" [commit message]")
        sys.exit(1)

    pr_title = sys.argv[1]
    commit_msg = sys.argv[2] if len(sys.argv) >= 3 else "add feature"

    print("开始执行自动化流程…")

    print("\n[1] git fetch")
    run("git fetch")

    print("\n[2] 扫描分支确定下一个 t 分支…")
    new_branch = get_next_t_branch()
    print(f"将创建新的 t 分支: {new_branch}")

    base_branch = detect_base_branch()
    print(f"检测到基础分支: {base_branch}")

    print(f"\n[3] 切换到基础分支 {base_branch}")
    run(f"git checkout {base_branch}")

    print("\n[4] 创建新分支")
    run(f"git checkout -b {new_branch}")
    print(f"创建新分支 {new_branch} 成功。")

    print("\n[5] 检查是否有更改")
    status = run("git status --porcelain")
    if not status.strip():
        print("没有检测到任何更改，提交与 PR 步骤跳过。")
        return

    print("\n[6] 提交更改")
    run("git add .")
    run(f"git commit -m \"auto commit: {commit_msg}\"")
    print(f"已提交更改: auto commit: {commit_msg}")

    print("\n[7] 推送分支到远程")
    run(f"git push origin {new_branch}")
    print(f"分支 {new_branch} 已推送到远程。")

    print("\n[8] 设置 GH 默认仓库（动态解析）")
    repo = get_repo_full_name()
    run(f"gh repo set-default {repo}", allow_fail=True)

    print("\n[9] 创建 Pull Request")
    body = f"auto commit: {commit_msg}"
    run(
        f"gh pr create --base {base_branch} --head {new_branch} "
        f"--title \"{pr_title}\" --body \"{body}\""
    )
    print("PR 创建完成。")

# ============================================================
if __name__ == "__main__":
    main()

