
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.models.user import User
from app.models.restaurant import Restaurant
from app.models.membership import RestaurantMembership
from app.models.refresh_token import RefreshToken

from app.schemas.auth import RegisterRequest

from app.core.password import hash_password, verify_password
from app.core.jwt import create_access_token
from app.core.config import settings

from app.core.refresh import (
    generate_refresh_token,
    hash_refresh_token,
    generate_token_family
)


class AuthService:

    # ==========================================
    # REGISTER
    # ==========================================

    @staticmethod
    async def register(
        db: AsyncSession,
        registration_data: RegisterRequest
    ):
        try:
            # 1. Check existing owner email
            existing_user = await db.execute(
                select(User).where(
                    User.email == str(registration_data.owner_email)
                )
            )

            if existing_user.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An account with this email already exists"
                )

            # 2. Check existing restaurant email
            existing_restaurant = await db.execute(
                select(Restaurant).where(
                    Restaurant.email == str(registration_data.restaurant_email)
                )
            )

            if existing_restaurant.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A restaurant with this email already exists"
                )

            # 3. Hash password
            password_hash = await run_in_threadpool(
                hash_password,
                registration_data.password
            )

            # 4. Create owner
            user = User(
                name=registration_data.owner_name,
                email=str(registration_data.owner_email),
                password_hash=password_hash
            )

            db.add(user)
            await db.flush()

            # 5. Create restaurant
            restaurant = Restaurant(
                name=registration_data.restaurant_name,
                email=str(registration_data.restaurant_email),
                phone=registration_data.phone,
                address=registration_data.address
            )

            db.add(restaurant)
            await db.flush()

            # 6. Create owner membership
            membership = RestaurantMembership(
                user_id=user.id,
                restaurant_id=restaurant.id,
                role="OWNER"
            )

            db.add(membership)
            await db.commit()
            await db.refresh(user)
            await db.refresh(restaurant)
            await db.refresh(membership)

            return {
                "message": "Registration successful",
                "user": user,
                "restaurant_id": restaurant.id,
                "role": membership.role
            }

        except HTTPException:
            await db.rollback()
            raise
        except IntegrityError:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account or restaurant with these details already exists"
            )
        except Exception:
            await db.rollback()
            raise

    # ==========================================
    # LOGIN
    # ==========================================

    @staticmethod
    async def login(
        db: AsyncSession,
        email: str,
        password: str
    ):

        # 1. Find user
        result = await db.execute(
            select(User).where(User.email == email)
        )

        user = result.scalar_one_or_none()

        # 2. Validate user
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
                headers={"WWW-Authenticate": "Bearer"}
            )

        # 3. Verify password
        password_valid = await run_in_threadpool(
            verify_password,
            password,
            user.password_hash
        )

        if not password_valid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
                headers={"WWW-Authenticate": "Bearer"}
            )

        # 4. Check account status
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is inactive"
            )

        # 5. Generate access token
        access_token = create_access_token(
            str(user.id)
        )

        # 6. Generate refresh token
        refresh_token = generate_refresh_token()

        # 7. Hash refresh token
        refresh_token_hash = hash_refresh_token(
            refresh_token
        )

        # 8. Generate token family
        token_family = generate_token_family()

        # 9. Calculate expiry
        expires_at = datetime.now(timezone.utc) + timedelta(
            days=settings.REFRESH_TOKEN_EXPIRE_DAYS
        )

        # 10. Store refresh token hash
        stored_token = RefreshToken(
            user_id=user.id,
            token_hash=refresh_token_hash,
            token_family=token_family,
            expires_at=expires_at
        )

        db.add(stored_token)

        try:
            await db.commit()
        except Exception:
            await db.rollback()
            raise

        # 11. Return both tokens
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer"
        }

    # ==========================================
    # REFRESH ACCESS TOKEN
    # ==========================================

    @staticmethod
    async def refresh_access_token(
        db: AsyncSession,
        refresh_token: str
    ):

        # 1. Hash incoming token
        incoming_hash = hash_refresh_token(refresh_token)

        now = datetime.now(timezone.utc)

        outcome = None
        token_response = None

        try:
            # 2. Find and lock refresh token
            result = await db.execute(
                select(RefreshToken)
                .where(
                    RefreshToken.token_hash == incoming_hash
                )
                .with_for_update()
            )

            stored_token = result.scalar_one_or_none()

            # 3. Reject unknown tokens
            if not stored_token:
                outcome = "invalid"

            # 4. Detect token reuse
            elif stored_token.revoked_at is not None:

                # Revoke all active tokens in this family
                await db.execute(
                    update(RefreshToken)
                    .where(
                        RefreshToken.token_family
                        == stored_token.token_family,
                        RefreshToken.revoked_at.is_(None)
                    )
                    .values(revoked_at=now)
                )

                outcome = "reuse"

            # 5. Check expiration
            elif stored_token.expires_at <= now:

                stored_token.revoked_at = now
                outcome = "expired"

            else:

                # 6. Find user
                user = await db.get(
                    User,
                    stored_token.user_id
                )

                # 7. Check account status
                if not user or not user.is_active:

                    await db.execute(
                        update(RefreshToken)
                        .where(
                            RefreshToken.token_family
                            == stored_token.token_family,
                            RefreshToken.revoked_at.is_(None)
                        )
                        .values(revoked_at=now)
                    )

                    outcome = "inactive"

                else:

                    # 8. Revoke old token
                    stored_token.revoked_at = now

                    # 9. Generate replacement refresh token
                    new_refresh_token = generate_refresh_token()

                    new_refresh_hash = hash_refresh_token(
                        new_refresh_token
                    )

                    # 10. Generate replacement access token
                    new_access_token = create_access_token(
                        str(user.id)
                    )

                    # 11. Store replacement in same family
                    new_stored_token = RefreshToken(
                        user_id=user.id,
                        token_hash=new_refresh_hash,
                        token_family=stored_token.token_family,
                        expires_at=now + timedelta(
                            days=settings.REFRESH_TOKEN_EXPIRE_DAYS
                        )
                    )

                    db.add(new_stored_token)

                    token_response = {
                        "access_token": new_access_token,
                        "refresh_token": new_refresh_token,
                        "token_type": "bearer"
                    }

            await db.commit()
        except Exception:
            await db.rollback()
            raise

        # 13. Handle invalid token scenarios
        if outcome == "reuse":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token reuse detected. Session revoked."
            )

        if outcome == "expired":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has expired"
            )

        if outcome == "inactive":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account is inactive"
            )

        if outcome == "invalid":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )

        return token_response

    # ==========================================
    # LOGOUT (REVOKE REFRESH TOKEN FAMILY)
    # ==========================================

    @staticmethod
    async def logout(
        db: AsyncSession,
        refresh_token: str
    ) -> dict[str, str]:
        incoming_hash = hash_refresh_token(refresh_token)
        now = datetime.now(timezone.utc)

        try:
            result = await db.execute(
                select(RefreshToken).where(
                    RefreshToken.token_hash == incoming_hash
                )
            )
            stored_token = result.scalar_one_or_none()
            if stored_token is not None:
                await db.execute(
                    update(RefreshToken)
                    .where(
                        RefreshToken.token_family == stored_token.token_family,
                        RefreshToken.revoked_at.is_(None),
                    )
                    .values(revoked_at=now)
                )
            await db.commit()
        except Exception:
            await db.rollback()
            raise

        return {"message": "Logged out successfully"}

    # ==========================================
    # USER MEMBERSHIPS
    # ==========================================

    @staticmethod
    async def get_user_memberships(
        db: AsyncSession,
        user_id,
    ) -> list[dict]:
        result = await db.execute(
            select(RestaurantMembership, Restaurant)
            .join(Restaurant, Restaurant.id == RestaurantMembership.restaurant_id)
            .where(RestaurantMembership.user_id == user_id)
            .order_by(RestaurantMembership.created_at.asc())
        )
        rows = result.all()
        return [
            {
                "membership_id": membership.id,
                "restaurant_id": restaurant.id,
                "restaurant_name": restaurant.name,
                "role": membership.role,
                "is_restaurant_active": restaurant.is_active,
            }
            for membership, restaurant in rows
        ]
