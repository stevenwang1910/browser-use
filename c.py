import subprocess
import re
import sys


# 获取 PR Title
if len(sys.argv) < 2:
    print("请提供 PR Title，例如: python auto.py \"你的 PR 标题\"")
    sys.exit(1)
pr_title = sys.argv[1]


def run(cmd, check=True):
    """运行命令并返回 stdout"""
    print(f"> {cmd}")
    p = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out_bytes, err_bytes = p.communicate()

    try:
        out = out_bytes.decode("utf-8").strip()
    except UnicodeDecodeError:
        out = out_bytes.decode("cp1252", errors="replace").strip()

    err = err_bytes.decode("utf-8", errors="replace").strip()

    if check and p.returncode != 0:
        print(f"命令失败，返回码 {p.returncode}，错误信息:\n{err}")
        raise RuntimeError(f"Command failed: {cmd}")

    return out


# ---------------------------
# 自动检测 remotes
# ---------------------------
def detect_github_remote():
    remotes_str = run("git remote -v")
    lines = remotes_str.split("\n")
    github_remotes = []

    for l in lines:
        m = re.search(r"(\S+)\s+(\S*github\.com\S*)", l)
        if m:
            github_remotes.append((m.group(1), m.group(2)))

    if not github_remotes:
        raise RuntimeError("找不到任何指向 GitHub 的 remote，请检查 git remote -v")

    # 优先使用 origin
    for name, url in github_remotes:
        if name == "origin":
            return name, url

    # 退而求其次使用第一个 GitHub remote
    return github_remotes[0]


# ---------------------------
# 自动判断主分支 main/master
# ---------------------------
def detect_default_branch():
    branches = run("git branch -a")
    if "main" in branches:
        return "main"
    if "master" in branches:
        return "master"
    raise RuntimeError("无法找到 main 或 master，请确认分支情况。")


# ---------------------------
# 获取下一 t 分支号
# ---------------------------
def get_next_t_branch():
    run("git fetch")
    branches = run("git branch -av", check=False)
    t_branches = re.findall(r"t(\d{2})", branches)

    numbers = [int(num) for num in t_branches] if t_branches else []
    next_num = max(numbers) + 1 if numbers else 1

    if next_num > 99:
        raise RuntimeError("t 分支已达 t99，无法继续。")

    new_branch = f"t{next_num:02d}"
    print(f"将使用新的 t 分支: {new_branch}")
    return new_branch


# ---------------------------
# 自动判断是否已有 gh 默认仓库
# ---------------------------
def detect_gh_default_repo():
    """若 gh repo view 能成功执行，说明默认仓库已配置"""
    try:
        run("gh repo view", check=True)
        return True
    except RuntimeError:
        return False


# ---------------------------
# 提取 owner/repo（无 .git）
# ---------------------------
def parse_repo_name(remote_url):
    m = re.search(r"github\.com[:/](.+?)(?:\.git)?$", remote_url)
    if not m:
        raise RuntimeError(f"无法解析仓库名: {remote_url}")
    return m.group(1)


# ---------------------------
# 检查是否有更改
# ---------------------------
def has_changes():
    status = run("git status --porcelain", check=False)
    return bool(status)


# ---------------------------
# 主流程
# ---------------------------
def main():
    print("开始执行自动化流程…")

    # 1. 自动检测 GitHub remote
    remote_name, remote_url = detect_github_remote()
    print(f"检测到 GitHub remote: {remote_name} -> {remote_url}")

    repo_full = parse_repo_name(remote_url)
    print(f"仓库识别为: {repo_full}")

    # 2. 自动检测 main/master
    base_branch = detect_default_branch()
    print(f"检测到默认主分支: {base_branch}")

    # 3. 自动检测/继承 gh 默认仓库
    if detect_gh_default_repo():
        print("检测到 gh 已有默认仓库，跳过 set-default")
    else:
        print("gh 默认仓库未设置，将为你自动设置…")
        run(f"gh repo set-default {repo_full}")

    # 4. 自动计算 t 分支
    new_branch = get_next_t_branch()

    # 5. 切回主分支
    run(f"git checkout {base_branch}")

    # 6. 创建或切换到 t 分支
    local_branches = run("git branch", check=False)
    if new_branch in local_branches:
        run(f"git checkout {new_branch}")
        print(f"分支 {new_branch} 已存在，直接切换。")
    else:
        run(f"git checkout -b {new_branch}")
        print(f"创建新分支 {new_branch} 成功。")

    # 7. 提交
    if has_changes():
        msg = "auto commit: add permission"
        run("git add .")
        run(f'git commit -m "{msg}"')
        print(f"已提交更改: {msg}")
    else:
        print("无更改，跳过 commit。")

    # 8. 推送
    run(f"git push {remote_name} {new_branch}")
    print(f"分支 {new_branch} 已推送。")

    # 9. 创建 PR
    body_msg = "auto commit: add permission"
    try:
        run(
            f'gh pr create --base {base_branch} --head {new_branch} '
            f'--title "{pr_title}" --body "{body_msg}"'
        )
        print(f"PR 创建成功: {pr_title}")
    except RuntimeError:
        print("PR 创建失败，可能是 PR 已存在或无变更。")


if __name__ == "__main__":
    main()

