"""
Bulk Import API Endpoints
─────────────────────────
POST /imports/contributions   → CSV upload for savings contributions
POST /imports/members         → CSV upload for bulk member registration
POST /imports/repayments      → CSV upload for loan repayments
GET  /imports/templates/{type} → Download CSV template
"""
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.models import User
from app.core.dependencies import require_admin, require_treasurer, get_current_user
from app.services.bulk_import_service import (
    BulkContributionImporter, BulkMemberImporter, BulkRepaymentImporter,
    CONTRIBUTIONS_TEMPLATE, MEMBERS_TEMPLATE, REPAYMENTS_TEMPLATE,
)

router = APIRouter(prefix="/imports", tags=["Bulk Import"])

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


def _validate_csv(file: UploadFile):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")


@router.post("/contributions")
async def import_contributions(
    file: UploadFile = File(..., description="CSV with columns: member_id, amount, channel, description, date"),
    default_channel: str = Query("payroll", description="Default payment channel if not in CSV"),
    default_description: str = Query("Bulk savings contribution"),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload a CSV file to post savings contributions for multiple members at once.
    Required columns: member_id, amount
    Optional columns: channel, description, date
    """
    _validate_csv(file)
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File too large (max 5MB)")

    result = await BulkContributionImporter.process(
        db=db,
        csv_content=content,
        cooperative_id=current_user.cooperative_id,
        recorded_by_id=current_user.id,
        default_channel=default_channel,
        default_description=default_description,
    )
    await db.commit()
    return result.to_dict()


@router.post("/members")
async def import_members(
    file: UploadFile = File(..., description="CSV with member details"),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload a CSV file to register multiple members at once.
    Required columns: first_name, last_name, phone
    Optional: middle_name, email, gender, occupation, employer, address, tier, nok_*, password
    """
    _validate_csv(file)
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File too large (max 5MB)")

    result = await BulkMemberImporter.process(
        db=db,
        csv_content=content,
        cooperative_id=current_user.cooperative_id,
        created_by=current_user,
    )
    await db.commit()
    return result.to_dict()


@router.post("/repayments")
async def import_repayments(
    file: UploadFile = File(..., description="CSV with loan repayments"),
    current_user: User = Depends(require_treasurer),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload a CSV to post loan repayments in bulk.
    Required columns: loan_number, amount, channel
    Optional: notes
    """
    _validate_csv(file)
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File too large (max 5MB)")

    result = await BulkRepaymentImporter.process(
        db=db,
        csv_content=content,
        cooperative_id=current_user.cooperative_id,
        recorded_by_id=current_user.id,
    )
    await db.commit()
    return result.to_dict()


@router.get("/templates/{template_type}")
async def download_template(
    template_type: str,
    current_user: User = Depends(get_current_user),
):
    """Download a blank CSV template for the specified import type"""
    templates = {
        "contributions": (CONTRIBUTIONS_TEMPLATE, "contributions_template.csv"),
        "members":       (MEMBERS_TEMPLATE,       "members_template.csv"),
        "repayments":    (REPAYMENTS_TEMPLATE,    "repayments_template.csv"),
    }
    if template_type not in templates:
        raise HTTPException(status_code=404, detail=f"Template '{template_type}' not found. Choose from: {list(templates.keys())}")

    content, filename = templates[template_type]
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
