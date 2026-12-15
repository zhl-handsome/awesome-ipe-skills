#!/usr/bin/env python3
"""校验仓库内的所有技能（每个技能是根目录下的一个文件夹）。

检查项：
  1. SKILL.md 存在且 frontmatter 可解析（--- 包裹的简单 YAML）
  2. 必填字段 name / description
  3. 目录名与 frontmatter 的 name 完全一致
  4. name 为 kebab-case
  5. description 长度在 20~1000 字之间
  6. SKILL.md 里的相对链接目标存在
  7. 未混入凭据（密码赋值、token、私钥、GitHub PAT）

用法：
    python tools/validate_skills.py [--root .]

退出码：0 全部通过；1 有错误。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LINK = re.compile(r"\]\(([^)]+)\)")
FENCE = re.compile(r"```.*?```", re.S)
SECRET_PATTERNS = [
    (re.compile(r"""(?i)(password|passwd|pwd)\s*[:=]\s*["'][^"'\r\n]{3,}["']"""), "疑似硬编码密码"),
    (re.compile(r"""gh[pousr]_[A-Za-z0-9]{20,}"""), "疑似 GitHub token"),
    (re.compile(r"""sk-[A-Za-z0-9]{20,}"""), "疑似 API key"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "私钥内容"),
    (re.compile(r"""(?i)(api[_-]?key|secret[_-]?key|access[_-]?token)\s*[:=]\s*["'][A-Za-z0-9._-]{12,}["']"""), "疑似硬编码 API key"),
]
SKIP_DIRS = {"tools", "template-skill", "node_modules"}


def strip_code_fences(text: str) -> str:
    """去掉围栏代码块，示例里的占位路径与 .env 片段不参与检查。"""
    return FENCE.sub("", text)


def parse_frontmatter(text: str) -> dict[str, str]:
    """返回 frontmatter 的键值（只支持单行 key: value）。"""
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    block = text[3:end]
    data: dict[str, str] = {}
    for line in block.splitlines():
        line = line.rstrip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def check_links(skill_md: Path, text: str, errors: list[str]) -> None:
    for target in LINK.findall(strip_code_fences(text)):
        target = target.strip().split("#", 1)[0].strip()
        if not target or target.startswith(("http://", "https://", "mailto:", "/", "#")):
            continue
        if "{{" in target or "..." in target or target.startswith("<"):
            continue
        path = (skill_md.parent / target).resolve()
        if not path.exists():
            errors.append(f"{skill_md.parent.name}: 链接目标不存在 -> {target}")


def check_secrets(skill_dir: Path, errors: list[str]) -> None:
    for file in skill_dir.rglob("*"):
        if not file.is_file() or file.suffix not in {".md", ".py", ".json", ".yml", ".yaml", ".txt", ".ini", ".sh", ".ps1"}:
            continue
        try:
            text = file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if file.suffix == ".md":
            text = strip_code_fences(text)
        for pattern, reason in SECRET_PATTERNS:
            for match in pattern.finditer(text):
                snippet = match.group(0)[:40].replace("\n", " ")
                errors.append(f"{file.name}: {reason} -> {snippet}")


def validate_skill(skill_dir: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"{skill_dir.name}: 缺少 SKILL.md"], warnings

    text = skill_md.read_text(encoding="utf-8")
    meta = parse_frontmatter(text)
    name = meta.get("name", "")
    desc = meta.get("description", "")

    if not meta:
        errors.append(f"{skill_dir.name}: frontmatter 缺失或格式错误（需 --- 包裹）")
    if not name:
        errors.append(f"{skill_dir.name}: frontmatter 缺少 name")
    elif name != skill_dir.name:
        errors.append(f"{skill_dir.name}: 目录名与 name 不一致（name={name}）")
    elif not KEBAB.match(name):
        errors.append(f"{skill_dir.name}: name 不是 kebab-case（{name}）")

    if not desc:
        errors.append(f"{skill_dir.name}: frontmatter 缺少 description")
    elif not 20 <= len(desc) <= 1000:
        errors.append(f"{skill_dir.name}: description 长度 {len(desc)}，应在 20~1000 之间")

    if "whenToUse" in meta and not meta["whenToUse"]:
        warnings.append(f"{skill_dir.name}: whenToUse 为空")

    check_links(skill_md, text, errors)
    check_secrets(skill_dir, errors)
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="校验 skills/ 下的技能")
    parser.add_argument("--root", default=".", help="仓库根目录，默认当前目录")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    dirs = sorted(
        d for d in root.iterdir()
        if d.is_dir()
        and not d.name.startswith(".")
        and d.name not in SKIP_DIRS
        and (d / "SKILL.md").is_file()
    )
    if not dirs:
        print("[WARN] 根目录下没有找到含 SKILL.md 的技能目录")

    total_errors: list[str] = []
    total_warnings: list[str] = []
    for d in dirs:
        errors, warnings = validate_skill(d)
        status = "OK  " if not errors else "FAIL"
        print(f"{status} {d.name}")
        total_errors.extend(errors)
        total_warnings.extend(warnings)

    for w in total_warnings:
        print(f"[WARN] {w}")
    for e in total_errors:
        print(f"[ERROR] {e}")

    print(f"\n检查 {len(dirs)} 个技能：{len(total_errors)} 个错误，{len(total_warnings)} 个警告")
    return 1 if total_errors else 0


if __name__ == "__main__":
    sys.exit(main())
