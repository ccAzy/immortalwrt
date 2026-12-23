#!/usr/bin/env python3
"""本地/CI 预检：workflow 里每个 run: 块过 bash -n，并检查 action 是否 pin 到 commit SHA。

为什么需要：workflow 的 run 块是字符串，YAML 校验通过不代表 shell 语法
正确。实测踩过两次——改一个 for 循环时把循环体删掉了，YAML 合法、CI 照
跑，9~30 分钟后才在 build 步骤报 `syntax error near unexpected token 'done'`。
这个脚本几秒钟就能把同类问题挡在前面。

检查项：
  1. YAML 可解析，且同一 mapping 内没有重复 key（PyYAML 默认后者覆盖前者）；
  2. 每个 step 的 run: 把 ${{ ... }} 替换成无害字面量后独立 `bash -n`；
  3. 每个 step 的 uses: 必须是 owner/repo@<40 位 commit SHA>
     （浮动 tag/branch 可被上游改写，等于远程代码执行；本地 ./ 与 docker:// 除外）。

用法：
    python3 scripts/check-workflow-shell.py .github/workflows/*.yml
环境变量：
    BASH_BIN  指定 bash 可执行文件（Windows 上要写 git-bash 的绝对路径，
             因为 PATH 里的 bash 可能是 WSL 的，认不了 C:/ 路径）
"""
import os
import re
import subprocess
import sys
import tempfile

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.stderr.write("缺少 PyYAML：pip install pyyaml（CI 上 apt install python3-yaml）\n")
    sys.exit(2)

BASH = os.environ.get("BASH_BIN", "bash")
# 模板表达式在 shell 里没有意义，替换成无害字面量只看语法
STUB = "cudy_tr3000-v1-ubootmod"
PINNED_USES = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[^@]*)?@[0-9a-f]{40}$")


class UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader，但同一 mapping 里出现重复 key 时直接报错。"""


def _construct_mapping(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise yaml.constructor.ConstructorError(
                None,
                None,
                "duplicate key: %r" % (key,),
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping
)


def check(path, totals):
    try:
        with open(path, encoding="utf-8") as fh:
            doc = yaml.load(fh, Loader=UniqueKeyLoader)
    except (OSError, yaml.YAMLError) as exc:
        print("[格式错] %s: %s" % (path, exc))
        return 1
    if not isinstance(doc, dict):
        print("[格式错] %s: 顶层不是 mapping" % path)
        return 1
    bad = 0
    jobs = doc.get("jobs") or {}
    for job_name, job in jobs.items():
        if not isinstance(job, dict):
            print("[格式错] %s / %s: job 不是 mapping" % (path, job_name))
            bad += 1
            continue
        for idx, step in enumerate(job.get("steps") or []):
            if not isinstance(step, dict):
                print("[格式错] %s / %s: step #%d 不是 mapping" % (path, job_name, idx))
                bad += 1
                continue
            name = step.get("name", "step#%d" % idx)
            uses = step.get("uses")
            if uses is not None:
                totals["actions"] += 1
                if not isinstance(uses, str):
                    print("[action 错] %s / %s / %s: uses 不是字符串" % (path, job_name, name))
                    bad += 1
                elif not (uses.startswith("./") or uses.startswith("docker://")) and not PINNED_USES.match(uses):
                    print("[action 未 pin] %s / %s / %s: %s（应为 owner/repo@<40位commit SHA>）" % (path, job_name, name, uses))
                    bad += 1
            script = step.get("run")
            if not script:
                continue
            totals["runs"] += 1
            body = re.sub(r"\$\{\{[^}]*\}\}", STUB, script)
            with tempfile.NamedTemporaryFile(
                "w", suffix=".sh", delete=False, encoding="utf-8", newline="\n"
            ) as fh:
                fh.write(body)
                tmp = fh.name
            try:
                r = subprocess.run(
                    [BASH, "-n", tmp],
                    capture_output=True,
                    text=True,
                    errors="replace",
                )
            finally:
                os.unlink(tmp)
            if r.returncode != 0:
                bad += 1
                print("[语法错] %s / %s / %s" % (path, job_name, name))
                print((r.stderr or r.stdout or "").strip()[:500])
    if bad == 0:
        print("OK  %s：%d 个 job 的 run 块 shell 语法通过，action 均已 pin" % (path, len(jobs)))
    return bad


def main(argv):
    if not argv:
        sys.stderr.write("用法: check-workflow-shell.py <workflow.yml> [更多.yml ...]\n")
        return 2
    totals = {"runs": 0, "actions": 0}
    bad = 0
    for path in argv:
        if not os.path.isfile(path):
            print("[格式错] 找不到 %s" % path)
            bad += 1
            continue
        bad += check(path, totals)
    if bad:
        print("FAIL  %d 处问题（共检查 %d 个 run 块、%d 个 action）" % (bad, totals["runs"], totals["actions"]))
        return 1
    print("OK  共 %d 个文件 / %d 个 run 块 shell 语法通过 / %d 个 action 已 pin 到 commit SHA" % (len(argv), totals["runs"], totals["actions"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
