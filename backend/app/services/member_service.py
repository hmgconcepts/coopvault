"""
Member Service — Business logic for member management
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload

from app.models.models import Member, User, SavingsAccount, MemberStatus, UserRole
from app.schemas.schemas import MemberCreate, MemberUpdate, MemberStatusUpdate
from app.core.security import hash_password, generate_member_id
from app.services.notification_service import NotificationService


class MemberService:

    @staticmethod
    async def get_next_sequence(db: AsyncSession, cooperative_id: str) -> int:
        result = await db.execute(
            select(func.count(Member.id)).where(Member.cooperative_id == cooperative_id)
        )
        return (result.scalar() or 0) + 1

    @staticmethod
    async def create_member(
        db: AsyncSession,
        cooperative_id: str,
        data: MemberCreate,
        created_by: User,
    ) -> Member:
        # Generate member ID
        year = datetime.now(timezone.utc).year
        seq = await MemberService.get_next_sequence(db, cooperative_id)
        member_id_str = generate_member_id(year, seq)

        # Create user account
        user = User(
            cooperative_id=cooperative_id,
            email=data.email or f"{data.phone}@coopvault.local",
            hashed_password=hash_password(data.password),
            role=UserRole.MEMBER,
            is_active=True,
            is_verified=False,
        )
        db.add(user)
        await db.flush()

        # Create member record
        member = Member(
            cooperative_id=cooperative_id,
            user_id=user.id,
            member_id=member_id_str,
            first_name=data.first_name,
            last_name=data.last_name,
            middle_name=data.middle_name,
            date_of_birth=data.date_of_birth,
            gender=data.gender,
            phone=data.phone,
            email=data.email,
            address=data.address,
            occupation=data.occupation,
            employer=data.employer,
            id_type=data.id_type,
            id_number=data.id_number,
            tier=data.tier,
            status=MemberStatus.PENDING,
            nok_name=data.nok_name,
            nok_phone=data.nok_phone,
            nok_relationship=data.nok_relationship,
            nok_address=data.nok_address,
        )
        db.add(member)
        await db.flush()

        # Create savings account
        account_number = f"SAV-{year}-{seq:05d}"
        savings = SavingsAccount(
            member_id=member.id,
            account_number=account_number,
        )
        db.add(savings)
        await db.flush()

        return member

    @staticmethod
    async def approve_member(
        db: AsyncSession,
        member: Member,
        approved_by: User,
    ) -> Member:
        member.status = MemberStatus.ACTIVE
        member.joined_date = datetime.now(timezone.utc)
        member.approved_by_id = approved_by.id
        member.approved_at = datetime.now(timezone.utc)
        member.user.is_verified = True
        await db.flush()

        # Send welcome notification
        await NotificationService.notify_member_approved(db, member)
        return member

    @staticmethod
    async def update_member(
        db: AsyncSession,
        member: Member,
        data: MemberUpdate,
    ) -> Member:
        for field, value in data.model_dump(exclude_none=True).items():
            setattr(member, field, value)
        member.updated_at = datetime.now(timezone.utc)
        await db.flush()
        return member

    @staticmethod
    async def update_status(
        db: AsyncSession,
        member: Member,
        data: MemberStatusUpdate,
        updated_by: User,
    ) -> Member:
        member.status = data.status
        if data.status == MemberStatus.EXITED:
            member.exit_date = datetime.now(timezone.utc)
        await db.flush()
        return member

    @staticmethod
    async def get_member_by_id(
        db: AsyncSession,
        member_id: str,
        cooperative_id: str,
    ) -> Optional[Member]:
        result = await db.execute(
            select(Member)
            .options(selectinload(Member.savings_account))
            .where(
                and_(
                    Member.id == member_id,
                    Member.cooperative_id == cooperative_id,
                )
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def get_members(
        db: AsyncSession,
        cooperative_id: str,
        status: Optional[MemberStatus] = None,
        search: Optional[str] = None,
        page: int = 1,
        per_page: int = 20,
    ) -> tuple[List[Member], int]:
        query = select(Member).where(Member.cooperative_id == cooperative_id)

        if status:
            query = query.where(Member.status == status)
        if search:
            search_term = f"%{search}%"
            query = query.where(
                Member.first_name.ilike(search_term) |
                Member.last_name.ilike(search_term) |
                Member.member_id.ilike(search_term) |
                Member.phone.ilike(search_term)
            )

        # Count
        count_result = await db.execute(
            select(func.count()).select_from(query.subquery())
        )
        total = count_result.scalar()

        # Paginate
        query = query.offset((page - 1) * per_page).limit(per_page)
        query = query.options(selectinload(Member.savings_account))
        result = await db.execute(query)
        members = result.scalars().all()

        return list(members), total
