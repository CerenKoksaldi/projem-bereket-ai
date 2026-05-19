"""Active business profile dependency — stateless, header-driven.

Reads `X-Business-Profile-ID` from the request header and validates it.
No module-level state, no global active profile. Each request carries its
own profile context, making the backend safe under concurrent use from
multiple tabs, devices, or test clients.

Usage in endpoints:

    from app.services.active_profile import CurrentProfileId

    @router.get("")
    async def list_things(
        profile_id: CurrentProfileId,
        db: DbSession,
    ):
        return await db.execute(
            select(Thing).where(Thing.business_profile_id == profile_id)
        )
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

DEFAULT_PROFILE_ID = 1
# Sanity bound — demo db has 2 profiles; tighten as new ones are added.
MAX_PROFILE_ID = 10_000


def get_current_profile_id(
    x_business_profile_id: Annotated[
        int | None,
        Header(
            alias="X-Business-Profile-ID",
            description="Active business profile id for this request.",
        ),
    ] = None,
) -> int:
    """Resolve the active business profile id from request headers.

    Returns DEFAULT_PROFILE_ID when no header is sent (demo convenience —
    direct curl calls and unit tests do not need to set the header).
    Raises 400 when the header is present but malformed/out-of-range.
    """
    if x_business_profile_id is None:
        return DEFAULT_PROFILE_ID

    if x_business_profile_id < 1 or x_business_profile_id > MAX_PROFILE_ID:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Business-Profile-ID geçersiz.",
        )

    return x_business_profile_id


# Convenience type alias — used as `profile_id: CurrentProfileId` in endpoints.
CurrentProfileId = Annotated[int, Depends(get_current_profile_id)]
