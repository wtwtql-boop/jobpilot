"""简历 Schema 互转。

涉及三套 Schema：
1. resume_parse.models.ResumeJSON       —— 中式分组（basic/expect/work/...）
2. 前端契约 dict（== mock-data.mockResumeJSON 形态，恰好与 1 同构）
3. resume_optimizer.views.ResumeData    —— 扁平（name/email/skills/experience/...）

关键映射（resume_parse → resume_optimizer）：
  basic.name                 → name
  basic.email                → email
  basic.phone                → phone
  basic.city                 → location
  basic.target               → summary（叠加 expect.direction）
  education[].school         → education[].institution
  education[].degree         → education[].degree
  education[].major          → education[].field
  education[].time           → education[].start_date / end_date（按 "-" 拆分）
  work[].company             → experience[].company
  work[].role                → experience[].position
  work[].time                → experience[].duration
  "\n".join(work[].points)   → experience[].description
  projects[].name            → projects[].name
  projects[].desc            → projects[].description
  projects[].time            → projects[].duration
  projects[].tags            → projects[].technologies
  skills.core+llm+infra+soft → skills（合并去重）
"""
from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger("jobpilot.adapters.resume")


# ---------------------------------------------------------------------------
# resume_parse → 前端 dict（无损同构）
# ---------------------------------------------------------------------------
def resume_parse_to_frontend(resume_json: Any) -> dict[str, Any]:
    """ResumeJSON 实例 → 前端契约 dict。"""
    if hasattr(resume_json, "model_dump"):
        return resume_json.model_dump()
    if hasattr(resume_json, "dict"):
        return resume_json.dict()
    return dict(resume_json)


# ---------------------------------------------------------------------------
# 前端 dict → resume_parse.ResumeJSON
# ---------------------------------------------------------------------------
def frontend_to_resume_parse(d: dict[str, Any]):
    """前端 dict → resume_parse.ResumeJSON 实例。"""
    from resume_parse import ResumeJSON  # 延迟导入：避免在 sys.path 注入前 import

    return ResumeJSON.model_validate(d)


# ---------------------------------------------------------------------------
# 前端 dict → resume_optimizer.ResumeData（核心字段映射）
# ---------------------------------------------------------------------------
def _split_time(s: str) -> tuple[str | None, str | None]:
    if not s:
        return None, None
    for sep in ("-", "—", "至", "~", "–"):
        if sep in s:
            left, _, right = s.partition(sep)
            return (left.strip() or None, right.strip() or None)
    return s.strip() or None, None


def frontend_to_optimizer_data(d: dict[str, Any]) -> dict[str, Any]:
    """前端 resumeJSON dict → resume_optimizer.ResumeData 可接受的 dict。

    返回 dict 而不是模型，便于直接喂给 OptimizeRequest。
    """
    basic: dict[str, Any] = d.get("basic") or {}
    expect: dict[str, Any] = d.get("expect") or {}
    skills_obj: dict[str, Any] = d.get("skills") or {}

    # 教育经历
    education: list[dict[str, Any]] = []
    for e in d.get("education") or []:
        start, end = _split_time(e.get("time", ""))
        education.append(
            {
                "institution": e.get("school") or "未知学校",
                "degree": e.get("degree") or "",
                "field": e.get("major"),
                "start_date": start,
                "end_date": end,
            }
        )

    # 工作经历
    experience: list[dict[str, Any]] = []
    for w in d.get("work") or []:
        points = w.get("points") or []
        experience.append(
            {
                "company": w.get("company") or "未知公司",
                "position": w.get("role") or "",
                "duration": w.get("time"),
                "description": "\n".join(points) if points else (w.get("role") or ""),
            }
        )

    # 项目
    projects: list[dict[str, Any]] = []
    for p in d.get("projects") or []:
        projects.append(
            {
                "name": p.get("name") or "未命名项目",
                "description": p.get("desc") or p.get("role") or "",
                "duration": p.get("time"),
                "technologies": list(p.get("tags") or []),
            }
        )

    # 技能合并去重（保持顺序）
    skills_merged: list[str] = []
    seen: set[str] = set()
    for bucket in ("core", "llm", "infra", "soft"):
        for s in skills_obj.get(bucket) or []:
            if s and s not in seen:
                seen.add(s)
                skills_merged.append(s)

    summary_parts: list[str] = []
    if basic.get("target"):
        summary_parts.append(basic["target"])
    direction = expect.get("direction") or []
    if direction:
        summary_parts.append("方向：" + "、".join(direction))

    return {
        "name": basic.get("name") or "候选人",
        "email": basic.get("email", ""),
        "phone": basic.get("phone", ""),
        "location": basic.get("city") or None,
        "summary": "\n".join(summary_parts) or None,
        "education": education,
        "skills": skills_merged,
        "projects": projects,
        "experience": experience,
        # publications / competitions：前端契约里没有，置空即可
        "publications": [],
        "competitions": [],
    }


def resume_parse_to_optimizer_data(resume_json: Any) -> dict[str, Any]:
    """resume_parse.ResumeJSON 实例 → resume_optimizer 可接受的 dict。"""
    return frontend_to_optimizer_data(resume_parse_to_frontend(resume_json))


# ---------------------------------------------------------------------------
# resume_optimizer 优化结果 → markdown
# ---------------------------------------------------------------------------
def optimized_resume_to_markdown(opt: dict[str, Any]) -> str:
    """把 resume_optimizer 优化后的 ResumeData dict 渲染成 markdown。

    resume_optimizer.api 默认产出 html_preview，没有现成 md，因此这里手写一份
    简洁的 markdown 渲染，供前端右侧 MD 编辑器使用 / SSE token 流切片。
    """
    name = opt.get("name") or "候选人"
    parts: list[str] = [f"# {name}"]
    contact: list[str] = []
    for k in ("email", "phone", "location", "linkedin", "github", "website"):
        v = opt.get(k)
        if v:
            contact.append(str(v))
    if contact:
        parts.append(" · ".join(contact))
    if opt.get("summary"):
        parts += ["", "## 自我介绍", str(opt["summary"]).strip()]

    if opt.get("skills"):
        parts += ["", "## 技能", "- " + "、".join(opt["skills"])]

    if opt.get("experience"):
        parts += ["", "## 工作经历"]
        for w in opt["experience"]:
            head = f"### {w.get('position', '')} · {w.get('company', '')}"
            if w.get("duration"):
                head += f"  ({w['duration']})"
            parts.append(head)
            if w.get("description"):
                for line in str(w["description"]).splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    parts.append(f"- {line}")

    if opt.get("projects"):
        parts += ["", "## 项目经历"]
        for p in opt["projects"]:
            head = f"### {p.get('name', '')}"
            if p.get("duration"):
                head += f"  ({p['duration']})"
            parts.append(head)
            if p.get("description"):
                parts.append(str(p["description"]))
            if p.get("technologies"):
                parts.append("- 技术栈：" + "、".join(p["technologies"]))

    if opt.get("education"):
        parts += ["", "## 教育经历"]
        for e in opt["education"]:
            head = f"### {e.get('institution', '')}"
            if e.get("degree"):
                head += f" · {e['degree']}"
            if e.get("field"):
                head += f" · {e['field']}"
            parts.append(head)
            time = " - ".join(filter(None, [e.get("start_date"), e.get("end_date")]))
            if time:
                parts.append(f"- {time}")

    return "\n".join(parts).strip() + "\n"


# ---------------------------------------------------------------------------
# 前端 style 字符串 ↔ optimizer 风格 id
# ---------------------------------------------------------------------------
_STYLE_FE_TO_OPT = {
    "bigtech": "big_tech",
    "big_tech": "big_tech",
    "research": "research",
    "product": "product",
    "algo": "algorithm",
    "algorithm": "algorithm",
    "backend": "backend",
}


def map_style(fe_style: str | None) -> str:
    return _STYLE_FE_TO_OPT.get((fe_style or "bigtech").lower(), "big_tech")
