#!/usr/bin/env python3
"""助力学 Skill 结构与口径自检（v1.9.0 新增）。

用途：在不改变任何教学规则的前提下，对技能包做"结构与口径一致性"校验，
把过去靠人工核对的项目发版清单变成可重复执行的检查。它检查的是
"文件是否齐全、版本是否一致、唯一权威源是否完好、硬约束关键词是否仍在"，
**不判断教学规则对不对**——规则正误只由 system-prompt.md 代码块与回归用例决定。

用法：
    python3 scripts/validate.py [技能包根目录]

退出码：0 全部通过；1 存在失败项。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# 期望存在的文件（相对技能包根目录）
REQUIRED_FILES = [
    "SKILL.md",
    "system-prompt.md",
    "usage-guide.md",
    "external-resources.md",
    "examples/few-shot.md",
    "examples/math-g5-fraction-pie.html",
    "examples/svg-animation-template.html",
    "references/eval-checklist.md",
    "scripts/validate.py",
]

# system-prompt.md 中必须出现的区块标签（规则正文的骨架）
REQUIRED_SECTIONS = [
    "<角色与教学理念>",
    "<年龄适配规则>",
    "<输入区>",
    "<引导模式>",
    "<教材版本适配规则>",
    "<工作流>",
    "<可视化生成规范>",
    "<节省 Token 规则>",
    "<对话导航与分支>",
    "<产物归档规则>",
    "<科目适配模块>",
    "<约束>",
]

# 硬约束的关键锚点：只要在规则正文里找得到，就说明该口径没有被误删
HARD_CONSTRAINT_ANCHORS = {
    "版本第一位": "教材版本是第一解析字段",
    "未指定不默认版本": "不得默认任何版本",
    "答案后置": "习题答案不得在题目区提前泄露",
    "防代劳": "不得把本助手生成的内容直接作为作业或考试答案提交",
    "代码动画优先": "首选且默认以 SVG/CSS 代码动画实现",
    "视频兜底先告知费用": "会产生额外费用",
    "实验安全提示": "实验安全提示",
    "语言档位向低靠": "语言向更低一档靠",
}

VERSION_RE = re.compile(r"^version:\s*(.+)$", re.MULTILINE)
VER_NUM_RE = re.compile(r"v?(\d+\.\d+\.\d+)")

checks_passed = 0
failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    """记录一次检查；失败时累积到全局 failures。"""
    global checks_passed
    if ok:
        checks_passed += 1
        print(f"  [PASS] {name}" + (f" — {detail}" if detail else ""))
    else:
        print(f"  [FAIL] {name}" + (f" — {detail}" if detail else ""))
        failures.append(name + (f" — {detail}" if detail else ""))


def name_ok(name: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name))


def main() -> int:
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    print(f"校验目标：{root}\n")

    # 1. 必需文件
    print("== 文件完整性 ==")
    missing = [f for f in REQUIRED_FILES if not (root / f).is_file()]
    check("必需文件齐全", not missing, f"缺失: {missing}" if missing else "")

    # 2. SKILL.md frontmatter
    print("\n== SKILL.md 元数据 ==")
    skill = (root / "SKILL.md").read_text(encoding="utf-8") if (root / "SKILL.md").is_file() else ""
    fm = re.match(r"^---\n(.*?)\n---", skill, re.DOTALL)
    check("存在 YAML frontmatter", bool(fm))
    ver_skill = None
    if fm:
        block = fm.group(1)
        m_name = re.search(r"^name:\s*(.+)$", block, re.MULTILINE)
        m_desc = re.search(r"^description:\s*(.+)$", block, re.MULTILINE)
        m_ver = re.search(r"^version:\s*(.+)$", block, re.MULTILINE)
        check("name 字段存在且符合小写连字符规范",
              bool(m_name) and name_ok(m_name.group(1).strip()) if m_name else False)
        check("description 字段存在且非空",
              bool(m_desc) and bool(m_desc.group(1).strip()) if m_desc else False)
        check("version 字段存在", bool(m_ver))
        if m_ver:
            n = VER_NUM_RE.search(m_ver.group(1))
            ver_skill = n.group(1) if n else None
    check("SKILL.md 行数 < 500（渐进披露规范）", len(skill.splitlines()) < 500,
          f"当前 {len(skill.splitlines())} 行")

    # 3. system-prompt.md 唯一代码块与区块骨架
    print("\n== 唯一权威源 ==")
    sp = (root / "system-prompt.md").read_text(encoding="utf-8") if (root / "system-prompt.md").is_file() else ""
    fence_count = sp.count("```")
    check("system-prompt.md 恰好一对代码块（规则唯一）", fence_count == 2,
          f"``` 出现 {fence_count} 次")
    missing_sec = [s for s in REQUIRED_SECTIONS if s not in sp]
    check("规则正文 12 个区块齐全", not missing_sec,
          f"缺失: {missing_sec}" if missing_sec else "")

    # 4. 硬约束锚点
    print("\n== 硬约束锚点 ==")
    missing_anchor = [k for k, v in HARD_CONSTRAINT_ANCHORS.items() if v not in sp]
    check("硬约束关键词仍在规则正文", not missing_anchor,
          f"缺失: {missing_anchor}" if missing_anchor else "")

    # 5. 版本号三处一致
    print("\n== 版本号一致性 ==")
    first_line = sp.splitlines()[0] if sp.splitlines() else ""
    m_sp = VER_NUM_RE.search(first_line)
    ver_sp = m_sp.group(1) if m_sp else None
    ug = (root / "usage-guide.md").read_text(encoding="utf-8") if (root / "usage-guide.md").is_file() else ""
    m_ug = re.search(r"当前版本\s*\*\*v?(\d+\.\d+\.\d+)\*\*", ug)
    ver_ug = m_ug.group(1) if m_ug else None
    versions = {"SKILL.md": ver_skill, "system-prompt.md 标题": ver_sp, "usage-guide.md": ver_ug}
    check("三处版本号一致", len(set(v for v in versions.values() if v)) == 1 and all(versions.values()),
          str(versions))

    # 6. 引用文件存在
    print("\n== 引用完整性 ==")
    refs = set(re.findall(r"`((?:examples|references|scripts)/[^`]+)`", skill))
    missing_ref = sorted(r for r in refs if not (root / r).is_file())
    check("SKILL.md 引用的资源文件存在", not missing_ref,
          f"缺失: {missing_ref}" if missing_ref else "")

    # 7. 口径去重：SKILL.md 不应再大段复述硬约束（应引用权威源）
    print("\n== 口径单一事实源 ==")
    check("SKILL.md 硬约束段标注为索引而非规则源",
          "索引，不是规则源" in skill and "以 `system-prompt.md` 代码块原文为准" in skill)
    check("system-prompt.md 分区索引标注为导航而非规则",
          "分区索引（导航用，不是规则）" in sp)

    # 汇总
    print("\n" + "=" * 40)
    if failures:
        print(f"结果：{checks_passed} 项通过，{len(failures)} 项失败")
        for f in failures:
            print(f"  - FAIL: {f}")
        return 1
    print(f"结果：全部 {checks_passed} 项通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
