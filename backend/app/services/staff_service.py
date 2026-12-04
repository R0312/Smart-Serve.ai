from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.password import hash_password
from app.models.membership import RestaurantMembership
from app.models.user import User
from app.schemas.staff import StaffCreateRequest, StaffUpdateRequest


class StaffService:
    """Service layer for managing restaurant staff memberships and roles."""

    @staticmethod
    async def list_staff(
        db: AsyncSession,
        restaurant_id: UUID,
    ) -> list[dict]:
        result = await db.execute(
            select(RestaurantMembership, User)
            .join(User, User.id == RestaurantMembership.user_id)
            .where(RestaurantMembership.restaurant_id == restaurant_id)
            .order_by(RestaurantMembership.created_at.asc())
        )
        return [
            {
                "membership_id": membership.id,
                "user_id": user.id,
                "restaurant_id": membership.restaurant_id,
                "name": user.name,
                "email": user.email,
                "role": membership.role,
                "is_active": user.is_active,
                "created_at": membership.created_at,
            }
            for membership, user in result.all()
        ]

    @staticmethod
    async def add_staff(
        db: AsyncSession,
        actor_membership: RestaurantMembership,
        data: StaffCreateRequest,
    ) -> dict:
        if data.role == "OWNER" and actor_membership.role != "OWNER":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an OWNER can assign the OWNER role",
            )

        email = str(data.email)
        user_result = await db.execute(select(User).where(User.email == email))
        user = user_result.scalar_one_or_none()

        if user is None:
            if not data.password:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Password is required when creating a new user account",
                )
            password_hash = await run_in_threadpool(hash_password, data.password)
            user = User(
                name=data.name,
                email=email,
                password_hash=password_hash,
            )
            db.add(user)
            await db.flush()
        else:
            existing_membership = await db.execute(
                select(RestaurantMembership).where(
                    RestaurantMembership.user_id == user.id,
                    RestaurantMembership.restaurant_id == actor_membership.restaurant_id,
                )
            )
            if existing_membership.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="User is already a staff member of this restaurant",
                )

        membership = RestaurantMembership(
            user_id=user.id,
            restaurant_id=actor_membership.restaurant_id,
            role=data.role,
        )
        db.add(membership)
        await db.commit()
        await db.refresh(membership)
        await db.refresh(user)

        return {
            "membership_id": membership.id,
            "user_id": user.id,
            "restaurant_id": membership.restaurant_id,
            "name": user.name,
            "email": user.email,
            "role": membership.role,
            "is_active": user.is_active,
            "created_at": membership.created_at,
        }

    @staticmethod
    async def update_staff(
        db: AsyncSession,
        actor_membership: RestaurantMembership,
        membership_id: UUID,
        data: StaffUpdateRequest,
    ) -> dict:
        result = await db.execute(
            select(RestaurantMembership, User)
            .join(User, User.id == RestaurantMembership.user_id)
            .where(
                RestaurantMembership.id == membership_id,
                RestaurantMembership.restaurant_id == actor_membership.restaurant_id,
            )
        )
        row = result.first()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Staff member not found",
            )
        membership, user = row

        if membership.role == "OWNER" and actor_membership.role != "OWNER":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an OWNER can modify an OWNER",
            )

        if data.role == "OWNER" and actor_membership.role != "OWNER":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an OWNER can promote someone to OWNER",
            )

        if data.role is not None and membership.role == "OWNER" and data.role != "OWNER":
            owner_count = await StaffService._count_owners(
                db, actor_membership.restaurant_id
            )
            if owner_count <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot demote the last OWNER of the restaurant",
                )

        if data.role is not None:
            membership.role = data.role
        if data.name is not None:
            user.name = data.name
        if data.is_active is not None:
            if not data.is_active and membership.user_id == actor_membership.user_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="You cannot deactivate your own account",
                )
            user.is_active = data.is_active

        await db.commit()
        await db.refresh(membership)
        await db.refresh(user)

        return {
            "membership_id": membership.id,
            "user_id": user.id,
            "restaurant_id": membership.restaurant_id,
            "name": user.name,
            "email": user.email,
            "role": membership.role,
            "is_active": user.is_active,
            "created_at": membership.created_at,
        }

    @staticmethod
    async def remove_staff(
        db: AsyncSession,
        actor_membership: RestaurantMembership,
        membership_id: UUID,
    ) -> dict[str, str]:
        result = await db.execute(
            select(RestaurantMembership).where(
                RestaurantMembership.id == membership_id,
                RestaurantMembership.restaurant_id == actor_membership.restaurant_id,
            )
        )
        membership = result.scalar_one_or_none()
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Staff member not found",
            )

        if membership.role == "OWNER":
            if actor_membership.role != "OWNER":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only an OWNER can remove an OWNER",
                )
            owner_count = await StaffService._count_owners(
                db, actor_membership.restaurant_id
            )
            if owner_count <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot remove the last OWNER of the restaurant",
                )

        await db.delete(membership)
        await db.commit()
        return {"message": "Staff member removed successfully"}

    @staticmethod
    async def _count_owners(db: AsyncSession, restaurant_id: UUID) -> int:
        res = await db.execute(
            select(func.count(RestaurantMembership.id)).where(
                RestaurantMembership.restaurant_id == restaurant_id,
                RestaurantMembership.role == "OWNER",
            )
        )
        return int(res.scalar_one())
