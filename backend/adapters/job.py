"""岗位 Schema 互转。

涉及三套：
1. resume_parse.JobItem        —— 字段恰好与前端 JobCard 一致
2. 前端 JobCard / RAGItem      —— api-contract.md
3. job_rag.JobPosting / JobMatchResult —— 字段更详细
4. resume_optimizer.JobRequirement —— 编排 optimize 时反向构造
"""
from __future__ import annotations

from typing import Any


# ---------------------------------------------------------------------------
# resume_parse.JobItem → 前端 JobCard
# ---------------------------------------------------------------------------
def jobitem_to_jobcard(item: Any) -> dict[str, Any]:
    if hasattr(item, "model_dump"):
        return item.model_dump()
    if hasattr(item, "dict"):
        return item.dict()
    return dict(item)


# ---------------------------------------------------------------------------
# 启发式补齐：search_jobs 在 mock provider 下返回的字段不全（score=0、skills=[]、reason=""）
# 这里基于简历画像 + queries 做兜底，让前端 UI 不再有空卡。
# ---------------------------------------------------------------------------
def _candidate_skills(resume_dict: dict[str, Any]) -> list[str]:
    skills_obj = resume_dict.get("skills") or {}
    out: list[str] = []
    for bucket in ("core", "llm", "infra"):
        for s in skills_obj.get(bucket) or []:
            if s and s not in out:
                out.append(s)
    return out


def enrich_jobcard(
    card: dict[str, Any],
    resume_dict: dict[str, Any],
    queries: list[str] | None = None,
) -> dict[str, Any]:
    """补齐 JobCard 缺字段：

    - skills 空：从 title + 简历技能里挑命中关键词
    - score 为 0：用 (skill_overlap*0.6 + query_overlap*0.4)*100 估一个 60-95 区间
    - reason 空：拼成"命中你的 X / Y 技能 + Q 检索词"

    保持已有字段不动。
    """
    out = dict(card)
    title = (out.get("title") or "") + " " + (out.get("company") or "")
    cand_skills = _candidate_skills(resume_dict)
    queries = queries or []

    # ---- skills ----
    if not out.get("skills"):
        hit = [s for s in cand_skills if s and s.lower() in title.lower()]
        if not hit:
            hit = cand_skills[:5]
        out["skills"] = hit[:5]

    # ---- score ----
    if not out.get("score"):
        skill_overlap = sum(1 for s in (out.get("skills") or []) if s in cand_skills)
        skill_score = min(skill_overlap, 5) / 5.0
        q_overlap = sum(
            1
            for q in queries
            if any(tok and tok in title for tok in (q or "").split())
        )
        q_score = min(q_overlap, 3) / 3.0 if queries else 0.7
        score = int(round(60 + (skill_score * 0.6 + q_score * 0.4) * 35))
        out["score"] = max(60, min(score, 95))

    # ---- reason ----
    if not out.get("reason"):
        skills_pool = out.get("skills") or []
        skills_text = "、".join(skills_pool[:3]) if skills_pool else "你的核心技能"
        out["reason"] = (
            f"该岗位与你的方向相符，命中 {skills_text} 等关键技能；"
            f"建议根据 JD 强调对应项目的量化产出。"
        )

    # ---- city / salary 容错 ----
    out.setdefault("city", "")
    out.setdefault("salary", "")
    out.setdefault("url", "")
    return out


# ---------------------------------------------------------------------------
# job_rag.JobMatchResult → 前端 RAGItem
# ---------------------------------------------------------------------------
def matchresult_to_ragitem(m: dict[str, Any]) -> dict[str, Any]:
    """JobMatchResult dict → 前端 mockRAGResults 形态。

    映射：
      job_id              → id
      title               → title
      url 城市信息缺失，前端 location 用 score_detail.location 兜底
      match_score (0-100) → score（前端可显示 0-100 或 0-1）
      matched_skills + match_reasons → hits
      missing_skills + mismatch_reasons → gaps
      resume_edit_focus → tip（取首条或拼接）
    """
    hits: list[str] = []
    gaps: list[str] = []
    for s in m.get("matched_skills") or []:
        hits.append(f"命中技能 {s}")
    for r in m.get("match_reasons") or []:
        if r:
            hits.append(str(r))
    for s in m.get("missing_skills") or []:
        gaps.append(f"缺少技能 {s}")
    for r in m.get("mismatch_reasons") or []:
        if r:
            gaps.append(str(r))
    edit_focus = m.get("resume_edit_focus") or []
    tip = "；".join(str(x) for x in edit_focus if x)

    return {
        "id": m.get("job_id") or m.get("id") or "",
        "title": m.get("title") or "",
        "location": (m.get("score_detail") or {}).get("location") or "",
        "score": m.get("match_score") or 0,
        "hits": hits,
        "gaps": gaps,
        "tip": tip,
        "url": m.get("url") or "",
        "company": m.get("company") or "",
    }


def enrich_ragitem(
    item: dict[str, Any],
    resume_dict: dict[str, Any],
    raw: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """RAG 兜底：当 hits/gaps/tip 全部为空时，用简历画像与 raw match 信息合成基础内容。

    这是 mock 模式（没接真 LLM 解释）下保证 UI 不空白的关键补丁。
    """
    out = dict(item)
    raw = raw or {}
    title = out.get("title") or ""
    cand_skills = _candidate_skills(resume_dict)

    # title + company 里命中的简历技能 → 命中提示
    if not out.get("hits"):
        hit_skills = [
            s for s in cand_skills if s and s.lower() in (title + " " + (out.get("company") or "")).lower()
        ]
        hits: list[str] = []
        if hit_skills:
            hits.append("命中【技能】：" + " / ".join(hit_skills[:5]))
        # 工作 / 项目命中（按关键词）
        work = (resume_dict.get("work") or [])[:1]
        for w in work:
            company = w.get("company") or ""
            role = w.get("role") or ""
            hits.append(f"命中【工作经历】：{company} · {role}".strip(" ·"))
        projects = (resume_dict.get("projects") or [])[:1]
        for p in projects:
            hits.append(f"命中【项目经验】：{p.get('name', '')}")
        if not hits:
            hits = ["命中候选人核心方向"]
        out["hits"] = hits

    # 差距：从 raw.missing_skills 优先；否则用一个稳健默认
    if not out.get("gaps"):
        missing = raw.get("missing_skills") or []
        if missing:
            out["gaps"] = ["JD 缺失技能：" + "、".join(missing[:3])]
        else:
            basic = resume_dict.get("basic") or {}
            exp = basic.get("experience") or "工作年限"
            out["gaps"] = [f"JD 可能要求更多年限的经验（当前 {exp}），可补强对应量化指标"]

    # tip 改进建议
    if not out.get("tip"):
        out["tip"] = (
            "建议在简历中突出量化指标（用户量 / 准确率 / AUC 等）、"
            "并把项目经验按 STAR 法重写以贴合该 JD 关键词。"
        )

    if not out.get("location"):
        out["location"] = raw.get("location") or ""
    if not out.get("score"):
        out["score"] = 80
    return out


# ---------------------------------------------------------------------------
# 前端 resumeJSON → job_rag.ResumeProfile dict
# ---------------------------------------------------------------------------
def frontend_to_resume_profile(d: dict[str, Any]) -> dict[str, Any]:
    """前端 resumeJSON → job_rag.schemas.ResumeProfile 兼容 dict。"""
    basic = d.get("basic") or {}
    expect = d.get("expect") or {}
    skills_obj = d.get("skills") or {}

    skills: list[str] = []
    for bucket in ("core", "llm", "infra", "soft"):
        for s in skills_obj.get(bucket) or []:
            if s and s not in skills:
                skills.append(s)

    education: list[dict[str, Any]] = []
    for e in d.get("education") or []:
        education.append(
            {
                "school": e.get("school"),
                "degree": e.get("degree"),
                "major": e.get("major"),
            }
        )

    projects: list[dict[str, Any]] = []
    for p in d.get("projects") or []:
        projects.append(
            {
                "name": p.get("name"),
                "description": p.get("desc"),
                "tech_stack": list(p.get("tags") or []),
            }
        )

    internships: list[dict[str, Any]] = []
    for w in d.get("work") or []:
        internships.append(
            {
                "company": w.get("company"),
                "role": w.get("role"),
                "time": w.get("time"),
                "points": list(w.get("points") or []),
            }
        )

    target_roles: list[str] = []
    if basic.get("role"):
        target_roles.append(basic["role"])
    for x in expect.get("direction") or []:
        if x and x not in target_roles:
            target_roles.append(x)

    return {
        "name": basic.get("name"),
        "education": education,
        "skills": skills,
        "projects": projects,
        "internships": internships,
        "target_roles": target_roles,
        "target_cities": list(expect.get("city") or []),
        "salary_expectation": expect.get("salary") or None,
    }


# ---------------------------------------------------------------------------
# 前端 JobCard → resume_optimizer.JobRequirement dict
# ---------------------------------------------------------------------------
def jobcard_to_job_requirement(card: dict[str, Any]) -> dict[str, Any]:
    """前端 JobCard → resume_optimizer.JobRequirement 可接受的 dict。

    JobCard 字段较少，缺失的 required_skills/responsibilities 等用 skills/reason 兜底。
    """
    skills = list(card.get("skills") or [])
    return {
        "title": card.get("title") or "目标岗位",
        "company": card.get("company") or "目标公司",
        "required_skills": skills,
        "preferred_skills": [],
        "responsibilities": [],
        "qualifications": [card["reason"]] if card.get("reason") else [],
        "salary_range": card.get("salary") or None,
        "location": card.get("city") or None,
        "min_years": 0,
        "max_years": 0,
    }


def synthesize_job_requirement(
    style: str, resume_dict: dict[str, Any]
) -> dict[str, Any]:
    """没有具体岗位卡时，根据 style + 简历技能合成一个 JobRequirement，
    供 /optimize_resume 路由使用。"""
    skills_obj = resume_dict.get("skills") or {}
    candidate_skills: list[str] = []
    for bucket in ("core", "llm", "infra"):
        for s in skills_obj.get(bucket) or []:
            if s and s not in candidate_skills:
                candidate_skills.append(s)
    style_to_title = {
        "big_tech": "大厂资深工程师",
        "research": "研究科学家",
        "product": "产品经理",
        "algorithm": "算法工程师",
        "backend": "后端开发工程师",
    }
    title = style_to_title.get(style, "目标岗位")
    return {
        "title": title,
        "company": "目标公司",
        "required_skills": candidate_skills[:10],
        "preferred_skills": candidate_skills[10:20],
        "responsibilities": [],
        "qualifications": [],
        "salary_range": None,
        "location": None,
        "min_years": 0,
        "max_years": 0,
    }
