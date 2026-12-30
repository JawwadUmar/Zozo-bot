from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db.models import Resume
from app.db.session import get_db
from app.schemas.common import MessageResponse
from app.schemas.profile import (
    CandidateProfileOut,
    CandidateProfileUpdate,
    PromptPreviewOut,
    ResumeApplyParseRequest,
    ResumeOut,
    ResumeParsePreviewOut,
)
from app.services.profile_service import ProfileService
from app.services.prompt_compiler_service import PromptCompilerService
from app.services.resume_parser_service import ResumeParserService

router = APIRouter(tags=["profile"])


def _to_resume_out(r: Resume) -> ResumeOut:
    return ResumeOut(
        id=r.id,
        profile_id=r.profile_id,
        original_filename=r.original_filename,
        sha256_hash=r.sha256_hash,
        mime_type=r.mime_type,
        file_size_bytes=r.file_size_bytes,
        parse_status=r.parse_status,
        parse_error=r.parse_error,
        llm_model_used=r.llm_model_used,
        is_active=r.is_active,
        uploaded_at=r.uploaded_at,
        has_extracted_text=bool((r.extracted_text or "").strip()),
    )


@router.get("/profile", response_model=CandidateProfileOut)
def get_profile(db: Session = Depends(get_db)) -> CandidateProfileOut:
    profile = ProfileService.get_or_create_active_profile(db)
    return CandidateProfileOut.model_validate(profile)


@router.put("/profile", response_model=CandidateProfileOut)
def update_profile(
    body: CandidateProfileUpdate,
    db: Session = Depends(get_db),
) -> CandidateProfileOut:
    updated = ProfileService.update_profile(db, body.model_dump(exclude_unset=True))
    return CandidateProfileOut.model_validate(updated)


@router.get("/profile/prompt-preview", response_model=PromptPreviewOut)
def get_prompt_preview(db: Session = Depends(get_db)) -> PromptPreviewOut:
    profile = ProfileService.get_or_create_active_profile(db)
    prompt = PromptCompilerService.compile_system_prompt(profile)
    is_override = bool(
        profile.use_custom_prompt_override and (profile.custom_prompt_override or "").strip()
    )
    return PromptPreviewOut(prompt=prompt, is_override=is_override)


@router.get("/resumes", response_model=list[ResumeOut])
def list_resumes(db: Session = Depends(get_db)) -> list[ResumeOut]:
    return [_to_resume_out(r) for r in ResumeParserService.list_resumes(db)]


@router.post("/resumes", response_model=ResumeOut, status_code=201)
async def upload_resume(
    file: UploadFile = File(...),
    activate: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> ResumeOut:
    content = await file.read()
    try:
        resume = ResumeParserService.save_upload(
            db,
            filename=file.filename or "resume.pdf",
            content=content,
            activate=activate,
        )
        return _to_resume_out(resume)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/resumes/{resume_id}/parse", response_model=ResumeParsePreviewOut)
def parse_resume(
    resume_id: int,
    db: Session = Depends(get_db),
) -> ResumeParsePreviewOut:
    try:
        preview = ResumeParserService.parse_resume(db, resume_id)
        return ResumeParsePreviewOut(**preview)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/resumes/{resume_id}/apply-parse", response_model=CandidateProfileOut)
def apply_parsed_resume(
    resume_id: int,
    body: ResumeApplyParseRequest,
    db: Session = Depends(get_db),
) -> CandidateProfileOut:
    try:
        updated = ResumeParserService.apply_parsed_fields(
            db,
            resume_id,
            selected_fields=body.selected_fields,
            apply_skills=body.apply_skills,
            apply_experiences=body.apply_experiences,
            apply_projects=body.apply_projects,
            apply_educations=body.apply_educations,
        )
        return CandidateProfileOut.model_validate(updated)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/resumes/{resume_id}/activate", response_model=ResumeOut)
def activate_resume(
    resume_id: int,
    db: Session = Depends(get_db),
) -> ResumeOut:
    resume = ResumeParserService.activate_resume(db, resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return _to_resume_out(resume)


@router.get("/resumes/{resume_id}/download")
def download_resume(
    resume_id: int,
    db: Session = Depends(get_db),
) -> FileResponse:
    resume = db.get(Resume, resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found.")
    path = Path(resume.stored_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored resume file is missing on disk.")
    return FileResponse(
        path=str(path),
        media_type=resume.mime_type,
        filename=resume.original_filename,
    )


@router.delete("/resumes/{resume_id}", response_model=MessageResponse)
def delete_resume(
    resume_id: int,
    db: Session = Depends(get_db),
) -> MessageResponse:
    deleted = ResumeParserService.delete_resume(db, resume_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return MessageResponse(ok=True, message="Resume deleted.")
