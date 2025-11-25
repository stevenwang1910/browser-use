import subprocess
import re
import sys

# 获取 PR Title
if len(sys.argv) < 2:
    print("请提供 PR Title，例如: python auto.py \"CN 测试标题\"")
    sys.exit(1)
pr_title = sys.argv[1]

def run(cmd, check=True):
    """执行命令，返回 stdout"""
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

# 获取下一个 t 分支编号
def get_next_t_branch():
    run("git fetch")
    branches = run("git branch -av")
    t_branches = re.findall(r"t(\d{2})", branches)
    numbers = [int(num) for num in t_branches] if t_branches else []
    next_num = max(numbers) + 1 if numbers else 1
    if next_num > 99:
        raise ValueError("t 分支编号超过 t99，无法创建新分支")
    new_branch = f"t{next_num:02d}"
    print(f"最新 t 分支编号: {numbers[-1] if numbers else 'None'}, 将创建新的 t 分支: {new_branch}")
    return new_branch

# 检查是否有未提交更改
def has_changes():
    status = run("git status --porcelain", check=False)
    return bool(status)

# 获取 owner/repo（无 .git）
def get_repo_full_name():
    url = run("git remote get-url origin")
    m = re.search(r"(?:github\.com[:/])([a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+)(?:\.git)?$", url)
    if not m:
        raise RuntimeError(f"无法解析 GitHub 仓库地址: {url}")
    repo = m.group(1)
    if repo.endswith(".git"):
        repo = repo[:-4]
    return repo

def main():
    print("开始执行自动化流程…")

    new_branch = get_next_t_branch()

    # 切换到基础分支
    base_branch = "main"
    try:
        run(f"git checkout {base_branch}")
    except RuntimeError:
        print(f"切换到 {base_branch} 失败，请确认本地状态是否干净")
        sys.exit(1)

    # 创建或切换新分支
    branches_list = run("git branch", check=False)
    if new_branch in branches_list:
        try:
            run(f"git checkout {new_branch}")
            print(f"分支 {new_branch} 已存在，直接切换。")
        except RuntimeError:
            print(f"分支 {new_branch} 存在但切换失败，请先处理本地更改。")
            sys.exit(1)
    else:
        run(f"git checkout -b {new_branch}")
        print(f"创建新分支 {new_branch} 成功。")

    # 提交所有更改
    if has_changes():
        commit_msg = f"auto commit: add permission"
        run("git add .")
        run(f'git commit -m "{commit_msg}"')
        print(f"已提交更改: {commit_msg}")
    else:
        print("没有检测到更改，跳过 commit 步骤。")

    # 推送分支
    run(f"git push origin {new_branch}")
    print(f"分支 {new_branch} 已推送到远程。")

    # 动态设置 gh 默认仓库
    repo_full_name = get_repo_full_name()
    run(f"gh repo set-default {repo_full_name}")
    print(f"已设置 gh 默认仓库为: {repo_full_name}")

    # 创建 PR
    body_msg = "auto commit: add permission"
    try:
        run(
            f'gh pr create --base {base_branch} --head {new_branch} '
            f'--title "{pr_title}" --body "{body_msg}"'
        )
        print(f"PR 创建成功: {pr_title}")
    except RuntimeError:
        print("PR 创建失败，可能原因: 无新提交，或 PR 已存在，已跳过。")

if __name__ == "__main__":
    main()

