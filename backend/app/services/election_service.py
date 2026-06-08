"""
Election Service — Cooperative board elections
"""
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func, update
from sqlalchemy.orm import selectinload

from app.models.phase4_models import (
    Election, ElectionCandidate, ElectionVote, ElectionStatus
)
from app.models.models import Member, MemberStatus, User
from pydantic import BaseModel


# ── Schemas ───────────────────────────────────────────────────────────────────
class ElectionCreate(BaseModel):
    title:                  str
    description:            Optional[str] = None
    position:               str
    nominations_open_at:    datetime
    nominations_close_at:   datetime
    voting_open_at:         datetime
    voting_close_at:        datetime
    min_savings_months:     int = 12


class NominateRequest(BaseModel):
    member_id:  str
    manifesto:  Optional[str] = None
    photo_url:  Optional[str] = None


class CastVoteRequest(BaseModel):
    candidate_id: str


# ── Service ───────────────────────────────────────────────────────────────────
class ElectionService:

    @staticmethod
    async def create(
        db: AsyncSession,
        cooperative_id: str,
        data: ElectionCreate,
        created_by: User,
    ) -> Election:
        election = Election(
            cooperative_id       = cooperative_id,
            title                = data.title,
            description          = data.description,
            position             = data.position,
            nominations_open_at  = data.nominations_open_at,
            nominations_close_at = data.nominations_close_at,
            voting_open_at       = data.voting_open_at,
            voting_close_at      = data.voting_close_at,
            min_savings_months   = data.min_savings_months,
            created_by_id        = created_by.id,
            status               = ElectionStatus.DRAFT,
        )
        db.add(election)
        await db.flush()
        return election

    @staticmethod
    async def open_nominations(db: AsyncSession, election_id: str) -> Election:
        election = await db.get(Election, election_id)
        if not election:
            raise ValueError("Election not found")
        if election.status != ElectionStatus.DRAFT:
            raise ValueError("Election is not in draft status")
        election.status     = ElectionStatus.OPEN
        election.updated_at = datetime.now(timezone.utc)
        await db.flush()
        return election

    @staticmethod
    async def nominate(
        db: AsyncSession,
        election_id: str,
        data: NominateRequest,
        cooperative_id: str,
    ) -> ElectionCandidate:
        election = await db.get(Election, election_id)
        if not election or election.status != ElectionStatus.OPEN:
            raise ValueError("Election is not open for nominations")

        now = datetime.now(timezone.utc)
        if not (election.nominations_open_at <= now <= election.nominations_close_at):
            raise ValueError("Nominations are not open at this time")

        # Check not already nominated
        dup = await db.execute(
            select(ElectionCandidate).where(
                and_(
                    ElectionCandidate.election_id == election_id,
                    ElectionCandidate.member_id   == data.member_id,
                )
            )
        )
        if dup.scalar_one_or_none():
            raise ValueError("Member is already nominated in this election")

        # Eligibility: member must be active in same cooperative
        member = await db.execute(
            select(Member).where(
                and_(Member.id == data.member_id, Member.cooperative_id == cooperative_id)
            )
        )
        m = member.scalar_one_or_none()
        if not m or m.status != MemberStatus.ACTIVE:
            raise ValueError("Member not found or not active")

        candidate = ElectionCandidate(
            election_id  = election_id,
            member_id    = data.member_id,
            manifesto    = data.manifesto,
            photo_url    = data.photo_url,
            is_approved  = False,
        )
        db.add(candidate)
        await db.flush()
        return candidate

    @staticmethod
    async def approve_candidate(
        db: AsyncSession, candidate_id: str
    ) -> ElectionCandidate:
        c = await db.get(ElectionCandidate, candidate_id)
        if not c:
            raise ValueError("Candidate not found")
        c.is_approved = True
        await db.flush()
        return c

    @staticmethod
    async def cast_vote(
        db: AsyncSession,
        election_id: str,
        voter: Member,
        candidate_id: str,
    ) -> ElectionVote:
        election = await db.get(Election, election_id)
        if not election:
            raise ValueError("Election not found")

        now = datetime.now(timezone.utc)
        if not (election.voting_open_at <= now <= election.voting_close_at):
            raise ValueError("Voting is not open at this time")

        # Check voter eligibility (tenure)
        if voter.joined_date:
            months = (now - voter.joined_date).days // 30
            if months < election.min_savings_months:
                raise ValueError(
                    f"You need at least {election.min_savings_months} months membership to vote"
                )

        # Check not already voted
        existing = await db.execute(
            select(ElectionVote).where(
                and_(
                    ElectionVote.election_id == election_id,
                    ElectionVote.voter_id    == voter.id,
                )
            )
        )
        if existing.scalar_one_or_none():
            raise ValueError("You have already voted in this election")

        # Validate candidate
        candidate = await db.execute(
            select(ElectionCandidate).where(
                and_(
                    ElectionCandidate.id          == candidate_id,
                    ElectionCandidate.election_id == election_id,
                    ElectionCandidate.is_approved == True,
                )
            )
        )
        c = candidate.scalar_one_or_none()
        if not c:
            raise ValueError("Candidate not found or not approved")

        vote = ElectionVote(
            election_id  = election_id,
            voter_id     = voter.id,
            candidate_id = candidate_id,
        )
        db.add(vote)

        # Increment vote count
        c.vote_count = (c.vote_count or 0) + 1

        await db.flush()
        return vote

    @staticmethod
    async def close_and_publish(
        db: AsyncSession,
        election_id: str,
        closed_by: User,
    ) -> Election:
        election = await db.get(Election, election_id)
        if not election:
            raise ValueError("Election not found")

        # Tally votes and find winner
        result = await db.execute(
            select(ElectionCandidate)
            .where(ElectionCandidate.election_id == election_id)
            .order_by(ElectionCandidate.vote_count.desc())
        )
        candidates = result.scalars().all()

        if candidates:
            winner = candidates[0]
            election.winner_id = winner.member_id

        election.status             = ElectionStatus.CONCLUDED
        election.results_published  = True
        election.updated_at         = datetime.now(timezone.utc)
        await db.flush()
        return election

    @staticmethod
    async def get_results(db: AsyncSession, election_id: str) -> dict:
        election = await db.get(Election, election_id)
        if not election:
            raise ValueError("Election not found")

        if not election.results_published:
            raise ValueError("Results have not been published yet")

        candidates_result = await db.execute(
            select(ElectionCandidate)
            .options(selectinload(ElectionCandidate.member))
            .where(ElectionCandidate.election_id == election_id)
            .order_by(ElectionCandidate.vote_count.desc())
        )
        candidates = candidates_result.scalars().all()

        total_votes = sum(c.vote_count or 0 for c in candidates)

        return {
            "election_id":   election_id,
            "title":         election.title,
            "position":      election.position,
            "status":        election.status.value,
            "total_votes":   total_votes,
            "winner_id":     election.winner_id,
            "candidates": [
                {
                    "candidate_id": c.id,
                    "member_id":    c.member.member_id if c.member else "—",
                    "name":         c.member.full_name  if c.member else "—",
                    "votes":        c.vote_count or 0,
                    "percentage":   round((c.vote_count or 0) / total_votes * 100, 1) if total_votes else 0,
                    "is_winner":    c.member_id == election.winner_id,
                }
                for c in candidates
            ],
        }
