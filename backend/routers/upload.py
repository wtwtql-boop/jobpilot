"""上传 + 解析路由。

- POST /upload_resume   multipart 上传，存进 storage.files，返回 fileId
- POST /parse_resume    取出 fileId 内容，调 resume_parse.parse_resume_text
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, File, HTTPException, UploadFile

from backend.adapters.resume import resume_parse_to_frontend
from backend.config import settings
from backend.schemas.frontend import ParseReq, ParseResp, UploadResp
from backend.storage.files import store

log = logging.getLogger("jobpilot.upload")

router = APIRouter()

_MAX_BYTES = settings.upload_max_size_mb * 1024 * 1024
_TEXT_MIMES = {
    "text/plain",
    "text/markdown",
    "text/html",
    "application/json",
    "application/octet-stream",
}


@router.post("/upload_resume", response_model=UploadResp)
async def upload_resume(file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > _MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"文件超过 {settings.upload_max_size_mb}MB 限制",
        )
    sf = store.put(data, name=file.filename or "resume", mime=file.content_type or "")
    log.info(
        "upload_resume name=%s size=%d mime=%s id=%s",
        sf.name,
        sf.size,
        sf.mime,
        sf.file_id,
    )
    return UploadResp(
        fileId=sf.file_id, fileName=sf.name, size=sf.size, mime=sf.mime or ""
    )


def _decode_resume(sf) -> str:
    """把上传的 bytes 解码成简历文本。

    支持 .md / .txt / .html 的 utf-8 直接解码；PDF/DOCX 等二进制格式
    暂不在编排层做提取，会让用户传文本格式或粘贴文本。
    """
    name = (sf.name or "").lower()
    mime = (sf.mime or "").lower()
    if any(name.endswith(ext) for ext in (".md", ".txt", ".html", ".htm", ".json")) or (
        mime in _TEXT_MIMES or mime.startswith("text/")
    ):
        try:
            return sf.data.decode("utf-8", errors="ignore")
        except Exception as e:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=f"解码失败：{e}")
    # 尝试通用 utf-8 解码（很多浏览器把 .txt 标成 application/octet-stream）
    try:
        text = sf.data.decode("utf-8")
        if text.strip():
            return text
    except UnicodeDecodeError:
        pass
    raise HTTPException(
        status_code=415,
        detail=f"暂不支持解析此格式：{name or mime or 'unknown'}。请上传 .md / .txt / .html 文本简历。",
    )


@router.post("/parse_resume", response_model=ParseResp)
async def parse_resume(req: ParseReq):
    sf = store.get(req.fileId)
    if sf is None:
        raise HTTPException(status_code=404, detail=f"fileId 不存在：{req.fileId}")

    text = _decode_resume(sf)

    # parse_resume_text 是同步函数（LLM 模式会发 HTTP，包到线程池避免阻塞 loop）
    from resume_parse import parse_resume_text

    try:
        resume_json, resume_md = await asyncio.to_thread(parse_resume_text, text)
    except Exception as e:  # noqa: BLE001
        log.exception("parse_resume_text failed")
        raise HTTPException(status_code=500, detail=f"解析失败：{type(e).__name__}: {e}")

    return ParseResp(
        fileId=req.fileId,
        resumeJSON=resume_parse_to_frontend(resume_json),
        resumeMD=resume_md or text,
    )
