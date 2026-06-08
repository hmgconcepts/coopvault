"""
CoopVault Seed Script (All Phases) — run once after alembic upgrade head
"""
import asyncio, uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from app.db.session import AsyncSessionLocal, engine, Base
from app.models.models import (
    Cooperative, User, UserRole, Member, MemberStatus, MemberTier,
    SavingsAccount, Transaction, TransactionType, PaymentChannel, LoanProduct
)
from app.models.phase4_models import (
    Branch, WelfareFund, FinancialYear, FYStatus, Election, ElectionStatus, MemberReferral, ReferralStatus
)
from app.core.security import hash_password

def uid(): return str(uuid.uuid4())
def now(): return datetime.now(timezone.utc)

async def seed():
    print("Seeding CoopVault...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        # Cooperative
        coop = Cooperative(id=uid(), name="Sunshine Thrift & Cooperative Society",
            slug="sunshine-coop", reg_number="RC-2024-00142",
            address="14 Cooperative Avenue, Lagos", phone="08001234567",
            email="info@sunshine-coop.org",
            savings_interest_rate=Decimal("0.05"), loan_interest_rate=Decimal("0.12"),
            late_penalty_rate=Decimal("0.02"), max_loan_multiplier=3, min_savings_months=3)
        db.add(coop); await db.flush()

        # Branches
        for code, name, addr in [("LGS-001","Lagos Island","14 Marina St"),("LGS-002","Victoria Island","25 Adeola Odeku"),("ABJ-001","Abuja FCT","12 Wuse Zone 3")]:
            db.add(Branch(id=uid(), cooperative_id=coop.id, name=f"{name} Branch", code=code, address=addr, is_active=True))
        await db.flush()

        # Admin users
        admin = User(id=uid(), cooperative_id=coop.id, email="admin@sunshine-coop.org",     hashed_password=hash_password("Admin@2026"),     role=UserRole.SUPER_ADMIN,  is_active=True, is_verified=True)
        treas = User(id=uid(), cooperative_id=coop.id, email="treasurer@sunshine-coop.org", hashed_password=hash_password("Treasurer@2026"), role=UserRole.TREASURER,    is_active=True, is_verified=True)
        loano = User(id=uid(), cooperative_id=coop.id, email="loans@sunshine-coop.org",     hashed_password=hash_password("LoanOff@2026"),   role=UserRole.LOAN_OFFICER, is_active=True, is_verified=True)
        for u in [admin, treas, loano]: db.add(u)
        await db.flush()

        # Loan products
        for name, rate, typ, max_a, tenor, mult, min_mo, guar in [
            ("Emergency Loan","0.10","reducing","500000",6,"2.00",1,1),
            ("Business Loan","0.12","reducing","5000000",24,"3.00",3,2),
            ("Education Loan","0.08","flat","2000000",12,"2.50",2,1),
            ("Housing Loan","0.10","reducing","10000000",36,"3.00",6,2),
        ]:
            db.add(LoanProduct(id=uid(), cooperative_id=coop.id, name=name,
                interest_rate=Decimal(rate), interest_type=typ, max_amount=Decimal(max_a),
                max_tenor_months=tenor, max_loan_multiplier=Decimal(mult),
                min_savings_months=min_mo, guarantors_required=guar, late_penalty_rate=Decimal("0.02")))
        await db.flush()

        # Members
        for seq, fn, ln, phone, email, tier, savings, months in [
            (1,"Adaeze","Okafor","08031234567","adaeze@email.com",MemberTier.REGULAR,450000,15),
            (2,"Emeka","Nwosu","07061234567","emeka@email.com",MemberTier.PREMIUM,1200000,28),
            (3,"Fatima","Bello","09091234567","fatima@email.com",MemberTier.REGULAR,280000,8),
            (4,"Ngozi","Adeleke","07031234567","ngozi@email.com",MemberTier.EXECUTIVE,3400000,42),
            (5,"Chukwudi","Eze","08121234567","chukwudi@email.com",MemberTier.REGULAR,175000,5),
        ]:
            joined = now() - timedelta(days=months*30)
            mu = User(id=uid(), cooperative_id=coop.id, email=email,
                hashed_password=hash_password("Member@2026"), role=UserRole.MEMBER,
                is_active=True, is_verified=True)
            db.add(mu); await db.flush()
            m = Member(id=uid(), cooperative_id=coop.id, user_id=mu.id,
                member_id=f"COOP-2025-{seq:04d}", first_name=fn, last_name=ln,
                phone=phone, email=email, tier=tier, status=MemberStatus.ACTIVE,
                joined_date=joined, approved_by_id=admin.id, approved_at=joined,
                savings_balance=Decimal(str(savings)),
                total_contributed=Decimal(str(savings+25000)), total_withdrawn=Decimal("25000"))
            db.add(m); await db.flush()
            acc = SavingsAccount(id=uid(), member_id=m.id, account_number=f"SAV-2025-{seq:05d}", balance=Decimal(str(savings)))
            db.add(acc); await db.flush()
            bal = Decimal("0")
            for mo in range(months, 0, -1):
                contrib = Decimal("50000") if seq < 4 else Decimal("100000")
                td = now() - timedelta(days=mo*30)
                db.add(Transaction(id=uid(), cooperative_id=coop.id, savings_account_id=acc.id,
                    reference=f"TXN-{td.strftime('%Y%m%d')}-{str(uuid.uuid4())[:6].upper()}",
                    type=TransactionType.SAVINGS_CREDIT, amount=contrib,
                    balance_before=bal, balance_after=bal+contrib,
                    channel=PaymentChannel.PAYROLL, description="Monthly contribution",
                    recorded_by_id=admin.id, created_at=td))
                bal += contrib
            print(f"  Member: {fn} {ln} (COOP-2025-{seq:04d})")

        # Phase 4 data
        db.add(WelfareFund(id=uid(), cooperative_id=coop.id, balance=Decimal("3240000"),
            total_received=Decimal("4800000"), total_disbursed=Decimal("1560000"), monthly_levy=Decimal("500")))
        db.add(FinancialYear(id=uid(), cooperative_id=coop.id, label="FY 2025",
            start_date=datetime(2025,1,1,tzinfo=timezone.utc), end_date=datetime(2025,12,31,23,59,59,tzinfo=timezone.utc),
            status=FYStatus.CLOSED, net_surplus=Decimal("2840000"), closed_by_id=admin.id, closed_at=now()-timedelta(days=135)))
        db.add(FinancialYear(id=uid(), cooperative_id=coop.id, label="FY 2026",
            start_date=datetime(2026,1,1,tzinfo=timezone.utc), end_date=datetime(2026,12,31,23,59,59,tzinfo=timezone.utc),
            status=FYStatus.OPEN))
        db.add(Election(id=uid(), cooperative_id=coop.id, title="Board Chairman 2026", position="Chairman",
            status=ElectionStatus.OPEN,
            nominations_open_at=datetime(2026,5,1,tzinfo=timezone.utc),
            nominations_close_at=datetime(2026,5,17,tzinfo=timezone.utc),
            voting_open_at=datetime(2026,5,20,tzinfo=timezone.utc),
            voting_close_at=datetime(2026,5,27,tzinfo=timezone.utc),
            min_savings_months=12, created_by_id=admin.id))
        await db.commit()

    print("\n✅ Seed complete!")
    print("Admin: admin@sunshine-coop.org / Admin@2026")
    print("Member: adaeze@email.com / Member@2026")
