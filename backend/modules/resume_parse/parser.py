"""
Resume parser — converts raw resume text (Markdown / plain text) into
structured JSON + formatted Markdown.

LLM mode: uses Claude API with a structured extraction prompt.
Heuristic mode: regex-based fallback when no API key is configured.
"""

from __future__ import annotations

import json
import os
import re

from dotenv import load_dotenv

from .models import ResumeJSON

load_dotenv()

_ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

RESUME_EXTRACTION_PROMPT = """You are a precise resume parser. Extract structured information from the resume below into JSON.

## Extraction Rules

1. **basic**: name, role (current/target job title), email, phone, city, age (if deducible), experience (e.g. "3 年"), target (desired roles)
2. **expect**: city (preferred cities list), salary (expected range string), direction (desired fields list)
3. **education[]**: school, major, degree, time, highlight (GPA, honors, lab — keep brief)
4. **work[]**: company, role, time, points[] (quantified achievements, one point per item)
5. **projects[]**: name, role, time, desc (1-2 sentence summary), tags[] (tech stack keywords)
6. **skills**: core (languages/frameworks), llm (LLM-related), infra (infrastructure), soft (soft skills)

## Guidelines
- Preserve original language (Chinese stays Chinese, English stays English).
- Extract ALL concrete numbers, percentages, metrics — keep them in the text.
- If a field is absent, use empty string / empty array — never guess.
- Combine adjacent lines that belong to the same logical item.
- For `skills`, categorize each skill into the most appropriate bucket.

Output ONLY valid JSON, no markdown fences, no commentary. Use this exact structure:

{
  "basic": { "name": "", "role": "", "email": "", "phone": "", "city": "", "age": null, "experience": "", "target": "" },
  "expect": { "city": [], "salary": "", "direction": [] },
  "education": [{ "school": "", "major": "", "degree": "", "time": "", "highlight": "" }],
  "work": [{ "company": "", "role": "", "time": "", "points": [] }],
  "projects": [{ "name": "", "role": "", "time": "", "desc": "", "tags": [] }],
  "skills": { "core": [], "llm": [], "infra": [], "soft": [] }
}

Resume text:
"""


def parse_resume_text(resume_text: str) -> tuple[ResumeJSON, str]:
    """
    Parse raw resume text into structured JSON + Markdown.

    Uses Claude when ANTHROPIC_API_KEY is set; falls back to regex otherwise.
    """
    if _ANTHROPIC_API_KEY and "sk-ant" in _ANTHROPIC_API_KEY:
        return _parse_with_claude(resume_text)
    return _parse_heuristic(resume_text)


def _parse_with_claude(resume_text: str) -> tuple[ResumeJSON, str]:
    from anthropic import Anthropic

    client = Anthropic(api_key=_ANTHROPIC_API_KEY)
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        temperature=0.0,
        system="You are a resume parsing system. Output only valid JSON. Never include markdown fences or extra text.",
        messages=[
            {"role": "user", "content": RESUME_EXTRACTION_PROMPT + resume_text}
        ],
    )

    raw = response.content[0].text.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

    data = json.loads(raw)
    resume_json = ResumeJSON(**data)
    resume_md = _build_resume_md(resume_json)
    return resume_json, resume_md


def _build_resume_md(resume_json: ResumeJSON) -> str:
    """Convert structured resume JSON back to Markdown."""
    b = resume_json.basic
    e = resume_json.expect

    lines = [f"# {b.name} · {b.role}", ""]

    header_parts = []
    if b.city:
        header_parts.append(f"📍 {b.city}")
    if b.email:
        header_parts.append(f"📧 {b.email}")
    if b.phone:
        header_parts.append(f"📱 {b.phone}")
    lines.append("> " + "  |  ".join(header_parts))

    if b.target:
        lines.append(f"> 🎯 目标岗位：{b.target}")
    if e.salary or e.city:
        salary_part = f"💰 期望薪资：{e.salary}" if e.salary else ""
        city_part = f"🏙 期望城市：{' / '.join(e.city)}" if e.city else ""
        lines.append(f"> {salary_part}  |  {city_part}".strip(" | "))
    lines.append("")

    lines.append("## 🎓 教育背景")
    lines.append("")
    for edu in resume_json.education:
        lines.append(f"- **{edu.school}** · {edu.major} · {edu.degree}（{edu.time}）")
        if edu.highlight:
            lines.append(f"  - {edu.highlight}")
    lines.append("")

    lines.append("## 💼 工作经历")
    lines.append("")
    for w in resume_json.work:
        lines.append(f"### {w.company} | {w.role} | {w.time}")
        for p in w.points:
            lines.append(f"- {p}")
    lines.append("")

    lines.append("## 🚀 项目经验")
    lines.append("")
    for proj in resume_json.projects:
        lines.append(f"### {proj.name}（{proj.time}）")
        lines.append(proj.desc)
        if proj.tags:
            lines.append("`" + "` `".join(proj.tags) + "`")
    lines.append("")

    lines.append("## 🛠 技能标签")
    lines.append("")
    skill_map = {
        "核心": resume_json.skills.core,
        "LLM": resume_json.skills.llm,
        "基建": resume_json.skills.infra,
        "软实力": resume_json.skills.soft,
    }
    for label, tags in skill_map.items():
        if tags:
            lines.append(f"- **{label}**：" + " · ".join(tags))
    lines.append("")

    return "\n".join(lines)


def _parse_heuristic(resume_text: str) -> tuple[ResumeJSON, str]:
    """Fallback regex-based parser for common Chinese resume patterns."""
    text = resume_text

    name = ""
    name_match = re.search(r"#\s*(.+?)(?:\s*[·|\-]\s*.+)?$", text, re.MULTILINE)
    if name_match:
        name = name_match.group(1).strip()

    role = ""
    role_match = re.search(r"#\s*.+?[·|\-]\s*(.+?)$", text, re.MULTILINE)
    if role_match:
        role = role_match.group(1).strip()

    email = ""
    email_match = re.search(r"[\w.\-+]+@[\w.\-]+\.[a-z]{2,}", text)
    if email_match:
        email = email_match.group(0)

    phone = ""
    phone_match = re.search(r"1[3-9]\d[\s\-]?\d{4}[\s\-]?\d{4}", text)
    if phone_match:
        phone = phone_match.group(0)

    city = ""
    city_match = re.search(r"📍\s*(.+?)(?:\s*\||\s*$)", text)
    if city_match:
        city = city_match.group(1).strip()

    target = ""
    target_match = re.search(r"🎯\s*目标岗位[：:]\s*(.+?)$", text, re.MULTILINE)
    if target_match:
        target = target_match.group(1).strip()

    salary = ""
    salary_match = re.search(r"💰\s*期望薪资[：:]\s*(.+?)(?:\s*\||\s*$)", text)
    if salary_match:
        salary = salary_match.group(1).strip()

    expect_cities: list[str] = []
    city_exp_match = re.search(r"🏙\s*期望城市[：:]\s*(.+?)$", text, re.MULTILINE)
    if city_exp_match:
        expect_cities = [c.strip() for c in city_exp_match.group(1).split("/")]

    experience = ""
    exp_match = re.search(r"(\d+)\s*年\s*(?:经验|工作)", text)
    if exp_match:
        experience = f"{exp_match.group(1)} 年"

    education = []
    edu_pattern = re.finditer(
        r"-\s*\*\*(.+?)\*\*\s*[·|]\s*(.+?)\s*[·|]\s*(本科|硕士|博士|MBA|学士|大专)\s*[（(](.+?)[）)]",
        text,
    )
    for m in edu_pattern:
        education.append({
            "school": m.group(1).strip(),
            "major": m.group(2).strip(),
            "degree": m.group(3).strip(),
            "time": m.group(4).strip(),
            "highlight": "",
        })

    work = []
    current_company = ""
    current_role = ""
    current_time = ""
    current_points = []

    for line in text.split("\n"):
        line = line.strip()
        work_header = re.match(r"###\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+)", line)
        if work_header and any(
            kw in line
            for kw in ["实习", "工程", "算法", "产品", "开发", "数据", "设计", "运营"]
        ):
            if current_company:
                work.append({
                    "company": current_company,
                    "role": current_role,
                    "time": current_time,
                    "points": current_points,
                })
            current_company = work_header.group(1).strip()
            current_role = work_header.group(2).strip()
            current_time = work_header.group(3).strip()
            current_points = []
        elif line.startswith("- ") and current_company:
            current_points.append(line[2:].strip())

    if current_company:
        work.append({
            "company": current_company,
            "role": current_role,
            "time": current_time,
            "points": current_points,
        })

    projects = []
    proj_blocks = re.split(r"###\s+(?=.+（\d{4})", text)
    for block in proj_blocks[1:]:
        lines_in_block = block.strip().split("\n")
        if not lines_in_block:
            continue
        header = lines_in_block[0].strip()
        proj_match = re.match(r"(.+?)（(\d{4}.\d{2}.*?)）", header)
        if not proj_match:
            continue
        proj_name = proj_match.group(1).strip()
        proj_time = proj_match.group(2).strip()
        proj_role = ""
        proj_desc = ""
        proj_tags = []

        for l in lines_in_block[1:]:
            l = l.strip()
            if l.startswith("`") and "`" in l[1:]:
                proj_tags = [t.strip("` ") for t in re.findall(r"`([^`]+)`", l)]
            elif l and not l.startswith("-") and not l.startswith(">"):
                proj_desc = l
            elif l.startswith("- **角色"):
                role_m = re.search(r"[\*：:]\s*(.+)$", l)
                if role_m:
                    proj_role = role_m.group(1).strip()

        projects.append({
            "name": proj_name,
            "role": proj_role,
            "time": proj_time,
            "desc": proj_desc,
            "tags": proj_tags,
        })

    skills_core = []
    skills_llm = []
    skills_infra = []
    skills_soft = []

    for line in text.split("\n"):
        line = line.strip()
        if "核心" in line and "**" in line:
            skills_core = _extract_skills_from_line(line)
        elif "LLM" in line and "**" in line:
            skills_llm = _extract_skills_from_line(line)
        elif ("基建" in line or "infra" in line.lower()) and "**" in line:
            skills_infra = _extract_skills_from_line(line)
        elif "软实力" in line and "**" in line:
            skills_soft = _extract_skills_from_line(line)
        elif any(kw in line for kw in ["产品", "技术理解", "工具"]) and "**" in line:
            if not skills_core:
                skills_core = _extract_skills_from_line(line)

    resume_json = ResumeJSON(
        basic={
            "name": name,
            "role": role,
            "email": email,
            "phone": phone,
            "city": city,
            "experience": experience,
            "target": target,
        },
        expect={"city": expect_cities, "salary": salary, "direction": []},
        education=education,
        work=work,
        projects=projects,
        skills={
            "core": skills_core,
            "llm": skills_llm,
            "infra": skills_infra,
            "soft": skills_soft,
        },
    )

    resume_md = _build_resume_md(resume_json)
    return resume_json, resume_md


def _extract_skills_from_line(line: str) -> list[str]:
    content = re.sub(r"^[-\s]*\*\*[^*]+\*\*\s*[：:]\s*", "", line)
    return [s.strip() for s in content.split("·") if s.strip()]
