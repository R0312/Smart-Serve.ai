
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.models.membership import RestaurantMembership


VALID_ROLES = {"OWNER", "MANAGER", "STAFF", "KITCHEN"}


def require_role(*allowed_roles: str):

    normalized_roles = {role.upper() for role in allowed_roles}

    invalid_roles = normalized_roles - VALID_ROLES
    if invalid_roles:
        raise ValueError(f"Invalid roles: {invalid_roles}")

    async def role_checker(
        restaurant_id: UUID = Header(..., alias="X-Restaurant-ID"),
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> RestaurantMembership:

        result = await db.execute(
            select(RestaurantMembership).where(
                RestaurantMembership.user_id == current_user.id,
                RestaurantMembership.restaurant_id == restaurant_id,
            )
        )

        membership = result.scalar_one_or_none()

        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this restaurant",
            )

        if membership.role.upper() not in normalized_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )

        return membership

    return role_checker
