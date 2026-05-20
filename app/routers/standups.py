from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.repositories.standup_repository import StandupRepository
from app.schemas.standup import StandupFeedbackRequest, StandupGenerateRequest, StandupRead
from app.services.standup_service import StandupService
from app.services.team_service import TeamService

router = APIRouter(prefix="/teams/{team_id}/standups", tags=["standups"])


@router.get("", response_model=list[StandupRead])
async def list_standups(
    team_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[StandupRead]:
    await TeamService(db).assert_team_member(user.id, team_id)
    rows = await StandupRepository(db).list_for_team(team_id)
    return [StandupRead.model_validate(r) for r in rows]


@router.post("/generate", response_model=StandupRead, status_code=status.HTTP_201_CREATED)
async def generate_standup(
    team_id: int,
    body: StandupGenerateRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StandupRead:
    svc = StandupService(db)
    standup = await svc.generate_standup(
        user,
        team_id,
        body.user_id,
        send_whatsapp=body.send_whatsapp,
        standup_date=body.standup_date,
    )
    return StandupRead.model_validate(standup)


@router.post("/{standup_id}/feedback", response_model=StandupRead)
async def manager_feedback(
    team_id: int,
    standup_id: int,
    body: StandupFeedbackRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StandupRead:
    svc = StandupService(db)
    standup = await svc.add_manager_feedback(user, team_id, standup_id, body.manager_feedback)
    return StandupRead.model_validate(standup)
