from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.repositories.activity_repository import ActivityRepository
from app.schemas.activity import ActivityLogRead, ActivityQuery
from app.services.team_service import TeamService

router = APIRouter(prefix="/teams/{team_id}/activities", tags=["activities"])


@router.get("", response_model=list[ActivityLogRead])
async def list_activities(
    team_id: int,
    query: Annotated[ActivityQuery, Depends()],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ActivityLogRead]:
    await TeamService(db).assert_team_member(user.id, team_id)
    rows = await ActivityRepository(db).list_for_team(
        team_id,
        user_id=query.user_id,
        source=query.source,
        limit=query.limit,
    )
    return [ActivityLogRead.model_validate(r) for r in rows]
