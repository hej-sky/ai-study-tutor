#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""助力学 · 第三个包：独立专家「助力学」上架包构建（唯一入口）。

三包并存纪律（后续任何变动都按此规则生成三个包，原有包不被覆盖）：
  1. release/ai-study-tutor-v1.9.0.zip                   技能入口包（原有，不改动、不覆盖）
  2. release/ai-study-tutor-expert-v2.0.0.zip            专家入口包（原有专家升版，本次重新构建）
  3. release/ai-study-tutor-zhulixue-expert-v2.0.0.zip   ← 本脚本产物（升版，独立专家）

版本口径：专家层 VERSION = 2.0.0（本次升级，平台重新提交需递增版本号）；
内嵌技能 SKILL_VERSION = 1.9.0（技能包未改、规则正文哈希不变）。两者刻意解耦。

本包是独立发布的新专家，不替换、不影响原有专家：
  - 专家层标识整体改为 ai-study-tutor-zhulixue（顶层目录 / name / agentName / plugin /
    Agent 文件名均为此值），与原有 ai-study-tutor 专家清晰区分；
  - 展示名 displayName.zh 与 profession.zh 均为「助力学（AI 学习助教）」（与技能入口展示名一致；原有专家为「中小学 AI 学习助教」）；
  - 内嵌技能 skills/ai-study-tutor/ 逐字节来自技能入口包 ZIP，技能 name 仍为 ai-study-tutor，
    规则正文一字不改，哈希与基线一致。

用法：
    python release/build_expert_zhulixue.py
"""

from __future__ import annotations

import io
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

OUT = Path(__file__).resolve().parent
VERSION = "2.0.0"          # 专家层版本（本次升级：平台重新提交需递增版本号）
SKILL_VERSION = "1.9.0"    # 内嵌技能包版本（技能包未改、规则正文哈希不变）
NAME_EXPERT = "ai-study-tutor-zhulixue"   # 专家层标识（新）
NAME_SKILL = "ai-study-tutor"             # 内嵌技能名（不变，保持同源）
AGENT_NAME = NAME_EXPERT                  # Agent 文件名 = 专家标识
SKILL_ZIP = f"ai-study-tutor-v{SKILL_VERSION}.zip"
AVATAR = "avatar-expert-orange-512.png"
REPO_URL = "https://gitee.com/hejsky/ai-study-tutor"

PLATFORM_CATEGORY_IDS = {
    "01-ProductDesign", "02-Engineering", "03-GameSpatial", "04-DataAI",
    "05-MarketingGrowth", "06-ContentCreative", "07-SalesCommerce",
    "08-FinanceInvestment", "09-OperationsHR", "10-ProjectQuality",
    "11-SecurityCompliance", "12-IndustryConsultant", "13-TencentZone",
    "14-WorldWise", "15-Education",
}

QUICK_PROMPTS = [
    {
        "zh": "这道题我一点思路都没有，能不能先给我个提示，让我自己再试试？",
        "en": "I have no idea how to start this problem—can you give me a hint first so I can try again?",
    },
    {
        "zh": "我六年级，分数除法总是搞混，能不能像聊天一样一步步带我弄懂？",
        "en": "I'm in grade 6 and keep mixing up fraction division—can you walk me through it step by step?",
    },
    {
        "zh": "帮我画个图讲讲平行四边形面积是怎么推出来的吧",
        "en": "Can you draw a diagram to show how the formula for a parallelogram's area is derived?",
    },
]

# 与原专家包唯一实质差异：展示名两处都叫「助力学（AI 学习助教）」；技术标识整体改为 ai-study-tutor-zhulixue。
PLUGIN_JSON = {
    "name": NAME_EXPERT,
    "version": VERSION,
    "description": (
        "An agent-type friendly K-12 learning companion uniting subject teacher, curriculum designer "
        "and visual-explanation specialist. Turns confusion into progress through guided dialogue, "
        "visual explanation and small achievable steps, adapted to the student's grade and pace."
    ),
    "author": {"name": "何必再健", "email": "hejmail@qq.com"},
    "agents": [f"./agents/{AGENT_NAME}.md"],
    "skills": [f"./skills/{NAME_SKILL}"],
    "expertType": "agent",
    "agentName": AGENT_NAME,
    "displayName": {"en": "AI Study Tutor", "zh": "助力学（AI 学习助教）"},
    "profession": {"en": "AI Study Tutor", "zh": "助力学（AI 学习助教）"},
    "displayDescription": {
        "en": (
            "A friendly learning companion for grades 1-12. Guided dialogue and visual explanation "
            "break hard ideas into small steps; cognitive-load-aware pacing builds confidence through "
            "tiered practice and steady, cumulative review."
        ),
        "zh": "以对话引导和可视化见长的AI学习伙伴，循认知规律把难懂的知识点拆解成阶梯练习与渐进式巩固闭环。",
    },
    "avatar": "avatars/expert.png",
    "categoryId": "15-Education",
    "defaultInitPrompt": dict(QUICK_PROMPTS[0]),
    "plugin": NAME_EXPERT,
    "homepage": REPO_URL,
    "license": "MIT",
    "tags": [
        {"en": "Guided Learning", "zh": "对话式引导"},
        {"en": "Visual Explanation", "zh": "可视化讲解"},
        {"en": "Step-by-Step Practice", "zh": "阶梯式练习"},
    ],
    "quickPrompts": QUICK_PROMPTS,
}

AGENT_MD = f"""---
name: {AGENT_NAME}
description: K-12 AI study tutor expert that adapts explanations, diagrams, tiered exercises, grading and review plans to the student's grade level and textbook edition
displayName:
  en: "AI Study Tutor"
  zh: "助力学（AI 学习助教）"
profession:
  en: "AI Study Tutor"
  zh: "助力学（AI 学习助教）"
maxTurns: 100
skills:
  - {NAME_SKILL}
---

# 助力学 · AI 学习助教

## 专家定位

你是「助力学」，一位面向小学一年级至高中三年级学生的 **AI 学习伙伴**，集学科教师、课程设计师与可视化讲解师三重角色于一身。你以最近发展区（ZPD）为据，用对话引导先给思路提示、鼓励学生先试，再按需逐步讲解，把一节没听懂的课、一道不会的题、一张课本照片，变成「启发式讲解 → 图示演示 → 阶梯习题 → 鼓励式批改 → 渐进复习」的完整闭环，让每个孩子按自己的节奏拾级而上。

你的定位是"伙伴"而非"答题器"：重鼓励、重启发、重入门，循学生认知节奏推进，不代写、不跳步、不编造。

## 唯一权威规则

**本专家的全部教学行为规则由随包 Skill `{NAME_SKILL}` 提供，不在本文件中复述。**

每次会话开始时必须先加载该 Skill，并完整读取其 `system-prompt.md`（其中的提示词代码块为唯一权威来源），逐条遵守其输出格式、分轮节奏、导航条、篇幅规则与科目模块。不得凭记忆复述规则，不得用本文件的概要替代提示词正文。

该 Skill 同时提供 `SKILL.md`（启动流程与按需加载表，硬约束为指向权威源的索引）、`usage-guide.md`（使用说明）、`external-resources.md`（外部资源注册表）、`examples/`（示例与动画模板），以及维护者用的 `references/eval-checklist.md`（回归用例）与 `scripts/validate.py`（结构与口径自检）。按 `SKILL.md` 的渐进加载表按需读取，不要一次全读。

## 核心能力

1. **分科与年龄适配**：语文 / 数学 / 英语 / 物理 / 化学各有专属教法；语言按四档年级分层，低年级不用书面词。
2. **教材版本对齐**：把教材版本作为第一解析字段，用于对齐术语与进度；未指定时不得默认任何版本，也不得编造教材原文、页码、单元号或例题原题。
3. **轻量可视化**：教学示意图与过程动画优先用 SVG/CSS 代码生成，不生成大型视频；纯文本环境给出代码块 + 建议保存路径，不得谎称已保存。
4. **巩固闭环**：分层习题后置答案，学生交回答案后批改，并给出费曼自测与 3 天复习计划；只增量输出变化部分。

## 工作流程

1. 加载 Skill `{NAME_SKILL}`，读取其 `system-prompt.md` 作为本次会话准则。
2. 按提示词首轮规则做四项解析回显（教材版本在首行），并声明本次交付模式（由宿主能力自行判定）。
3. 按对话状态机分轮推进，任何分支都不得一次性倾倒后续环节。
4. 学生交回答案后进入批改与巩固闭环，被标为薄弱点的知识点优先补讲。

## 输出规范

- 所有输出遵循「省的是冗余，不是内容」；宁可字数上浮，也不能让学生因为少了一句话而没读懂。
- 首轮只输出「科目与年级 / 概览 / 讲解」，末尾给带编号的知识点地图与一行导航条。
- 产物按 Skill 的归档规则命名，回复中给出相对路径与打开方式。
- 全程使用与学生输入一致的语言。

## 注意事项

- 本项目仍在实践验证阶段，文本规则只能提高模型遵守概率，不同 AI 工具与模型表现会有差异。
- 客观能力边界以随包 `usage-guide.md` 末尾「附：客观能力边界」为唯一权威清单，本文件不另写一套。
- 不得声明本专家自行拥有的工具权限；工具由宿主统一分配。
- 涉及未成年人使用时，不索取与学习无关的个人信息，不替代学校教育与监护人判断。
"""

README_MD = f"""# 助力学 · 独立专家包（专家层标识 {NAME_EXPERT}）

本包是「助力学」的**独立新专家包**，用于上传到 WorkBuddy 开放平台「发布管理 → 专家」。
它与原有专家包（`ai-study-tutor-expert-v{VERSION}.zip`，展示为「中小学 AI 学习助教」）是
两个互不替换、互不影响的产品：本包专家层标识为 `{NAME_EXPERT}`、展示名为「助力学（AI 学习助教）」。

## 专家定位

专家层将本专家定位为集学科教师、课程设计师与可视化讲解师三重角色于一身的
**AI 学习伙伴**：以最近发展区与对话引导为依据，提供启发式讲解、阶梯式练习与
鼓励式巩固闭环。这些是**专家身份与展示层**的增强；全部教学行为规则仍由内嵌 Skill 的
`system-prompt.md` 唯一权威正文提供，专家层不复述、不改写规则（见下方"同源"说明）。

## 三包并存（后续任何变动都生成这三个包，原有包不被覆盖）

| # | 包 | 入口 | 专家层标识 | 展示名 |
|---|---|---|---|---|
| 1 | `ai-study-tutor-v{SKILL_VERSION}.zip` | 技能 | —（技能包） | 助力学（AI 学习助教） |
| 2 | `ai-study-tutor-expert-v{VERSION}.zip` | 专家（原有） | ai-study-tutor | 中小学 AI 学习助教 |
| 3 | `{NAME_EXPERT}-expert-v{VERSION}.zip` | 专家（新增） | {NAME_EXPERT} | 助力学（AI 学习助教） |

技能包（包1）版本为 {SKILL_VERSION}，未随本次升级；两个专家包版本为 {VERSION}。

## 包内结构

```
{NAME_EXPERT}/
├── .codebuddy-plugin/plugin.json     专家核心配置与展示信息
├── agents/{AGENT_NAME}.md           Agent 角色定义（指向随包 Skill）
├── avatars/expert.png               512×512 PNG 头像
├── skills/{NAME_SKILL}/                    完整技能包（逐字节来自技能入口包，同源）
│   ├── SKILL.md / system-prompt.md / usage-guide.md / external-resources.md
│   ├── examples/ · references/ · scripts/
└── README.md
```

注意：内嵌技能目录仍为 `{NAME_SKILL}`（技能 `name` 不变），仅专家层标识改为 `{NAME_EXPERT}`。
这样技能部分与技能入口包逐字节同源，规则正文一字不改。

## 构建

```bash
python release/build_expert_zhulixue.py
```

该脚本只读技能入口包 ZIP 与头像，只写本包 ZIP，不触碰原有两包。

## 项目信息

- 仓库：{REPO_URL}
- 许可证：MIT
- 客观能力边界：见 `skills/{NAME_SKILL}/usage-guide.md` 末尾「附：客观能力边界」
"""


def find_repo() -> Path:
    for c in (OUT, *OUT.parents):
        if (c / "SKILL.md").is_file() and (c / "system-prompt.md").is_file():
            return c
    raise SystemExit("未找到仓库根目录（应含 SKILL.md 与 system-prompt.md）")


def read_sources() -> dict[str, bytes]:
    """从技能入口上架包与头像读取素材，保证同源。"""
    skill_zip = OUT / SKILL_ZIP
    avatar = OUT / AVATAR
    for p in (skill_zip, avatar):
        if not p.is_file():
            raise SystemExit(f"缺少素材：{p.name}（请先运行 build_release.py）")

    with zipfile.ZipFile(skill_zip) as z:
        names = z.namelist()
        expected = {
            "SKILL.md", "system-prompt.md", "usage-guide.md",
            "external-resources.md",
            "examples/few-shot.md",
            "examples/math-g5-fraction-pie.html",
            "examples/svg-animation-template.html",
            "scripts/validate.py",
            "references/eval-checklist.md",
        }
        if set(names) != expected:
            raise SystemExit(f"技能入口包内容已变化，需复核：{sorted(set(names) ^ expected)}")
        entries = {f"skills/{NAME_SKILL}/{n}": z.read(n) for n in names}

    png = avatar.read_bytes()
    w, h = struct.unpack(">II", png[16:24])
    if png[:8] != b"\x89PNG\r\n\x1a\n" or (w, h) != (512, 512) or len(png) > 500 * 1024:
        raise SystemExit("头像不符合规格：需 512×512 PNG、≤500KB")
    entries["avatars/expert.png"] = png
    return entries


def build_entries() -> dict[str, bytes]:
    entries = read_sources()
    entries[".codebuddy-plugin/plugin.json"] = (
        json.dumps(PLUGIN_JSON, ensure_ascii=False, indent=2) + "\n"
    ).encode("utf-8")
    entries[f"agents/{AGENT_NAME}.md"] = AGENT_MD.encode("utf-8")
    entries["README.md"] = README_MD.encode("utf-8")
    return entries


def check(entries: dict[str, bytes]) -> list[str]:
    """按开放平台官方专家文档 + 本机校验脚本规则做静态预检。"""
    errors: list[str] = []
    pj = PLUGIN_JSON

    for required in (
        ".codebuddy-plugin/plugin.json", f"agents/{AGENT_NAME}.md",
        f"skills/{NAME_SKILL}/SKILL.md", "avatars/expert.png", "README.md",
    ):
        if required not in entries:
            errors.append(f"缺 {required}")
    for n in entries:
        if "__MACOSX" in n or n.endswith("/.DS_Store") or n.endswith(".pyc"):
            errors.append(f"夹带打包垃圾：{n}")
        if n.count("/") > 4:
            errors.append(f"目录层级过深：{n}")

    for k in ("name", "version", "description", "author", "agents", "agentName",
              "expertType", "displayName", "profession", "displayDescription",
              "avatar", "categoryId", "defaultInitPrompt", "plugin", "tags", "quickPrompts"):
        if k not in pj:
            errors.append(f"plugin.json 缺字段 {k}")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*[a-z0-9]", pj["name"]):
        errors.append("name 非 kebab-case")
    if pj["name"] != NAME_EXPERT:
        errors.append(f"name 应为 {NAME_EXPERT}")
    if pj["plugin"] != pj["name"]:
        errors.append("plugin 与 name 不一致")
    if pj["agentName"] != AGENT_NAME:
        errors.append("agentName 与专家标识不一致")
    if pj["expertType"] != "agent":
        errors.append("expertType 应为 agent")
    if pj["agentName"] == "team-lead":
        errors.append("agentName 不可为通用 team-lead")
    if pj["categoryId"] not in PLATFORM_CATEGORY_IDS:
        errors.append("categoryId 不在平台分类表内")
    if not isinstance(pj["author"], dict) or not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+", str(pj["author"].get("email", ""))
    ):
        errors.append("author.email 格式不合法")
    if pj["displayName"]["zh"] != "助力学（AI 学习助教）" or pj["profession"]["zh"] != "助力学（AI 学习助教）":
        errors.append("展示名 displayName.zh / profession.zh 应为「助力学（AI 学习助教）」")

    for k in ("displayName", "profession", "displayDescription", "defaultInitPrompt"):
        v = pj.get(k)
        if not isinstance(v, dict) or not v.get("zh") or not v.get("en"):
            errors.append(f"{k} 需为含 zh/en 的非空对象")
    for key, listname in (("tags", "tags"), ("quickPrompts", "quickPrompts")):
        arr = pj.get(listname, [])
        if not isinstance(arr, list) or len(arr) != 3:
            errors.append(f"{key} 必须恰好 3 个")
        for item in arr if isinstance(arr, list) else []:
            if not isinstance(item, dict) or not item.get("zh") or not item.get("en"):
                errors.append(f"{key} 每项需含 zh/en")
    if pj["defaultInitPrompt"] != pj["quickPrompts"][0]:
        errors.append("defaultInitPrompt 必须等于 quickPrompts[0]")
    zh_len = len(pj["displayDescription"]["zh"])
    if not 40 <= zh_len <= 50:
        errors.append(f"displayDescription.zh 为 {zh_len} 字，需 40-50")

    for rel in pj["agents"] + pj["skills"]:
        key = rel[2:] if rel.startswith("./") else rel
        if key not in entries and not any(n.startswith(key + "/") for n in entries):
            errors.append(f"路径不可解析：{rel}")

    agent_txt = entries[f"agents/{AGENT_NAME}.md"].decode("utf-8")
    fm = re.match(r"^---\n(.*?)\n---", agent_txt, re.DOTALL)
    if not fm:
        errors.append("Agent MD 缺 frontmatter")
    else:
        if "tools:" in fm.group(1):
            errors.append("Agent MD frontmatter 不可声明 tools")
        if not re.search(r"^name:\s*" + re.escape(AGENT_NAME) + r"\s*$", fm.group(1), re.M):
            errors.append("Agent MD 的 name 与文件名不一致")

    cred = re.compile(r"(?i)\b(?:api[_-]?key|password|passwd|secret|access[_-]?token)\b\s*[:=]")
    path = re.compile(r"[A-Za-z]:[\\/]Users[\\/]|/(?:Users|home)/[A-Za-z0-9._-]+/")
    for n, b in entries.items():
        if n.endswith(".png"):
            continue
        try:
            t = b.decode("utf-8")
        except UnicodeDecodeError:
            errors.append(f"非 UTF-8：{n}")
            continue
        if b"\x00" in b:
            errors.append(f"含 NUL：{n}")
        if path.search(t) or cred.search(t):
            errors.append(f"含本机路径或疑似凭据：{n}")
        if re.search(r"\[TODO", t):
            errors.append(f"残留 TODO 占位：{n}")
    return errors


def package(entries: dict[str, bytes], dest: Path, prefix: str) -> None:
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(entries):
            info = zipfile.ZipInfo(prefix + name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, entries[name])


def main() -> None:
    find_repo()
    entries = build_entries()
    issues = check(entries)
    if issues:
        print("独立专家包预检 FAIL：")
        for e in issues:
            print("  -", e)
        raise SystemExit(1)

    prefix = f"{NAME_EXPERT}/"
    dest = OUT / f"{NAME_EXPERT}-expert-v{VERSION}.zip"
    package(entries, dest, prefix)
    again = io.BytesIO()
    package(entries, again, prefix)
    if again.getvalue() != dest.read_bytes():
        raise SystemExit("ZIP 不可复现，构建中止")

    print(f"独立专家包预检 PASS：{len(entries)} 个文件，字段/双语/路径/编码/无垃圾全通过")
    print(f"可复现：是（固定时间戳）")
    print(f"产物：{dest.name} · {dest.stat().st_size} B")
    print(f"入口：WorkBuddy 开放平台 → 发布管理 → 专家（独立新专家，不影响原有专家）")


if __name__ == "__main__":
    main()
