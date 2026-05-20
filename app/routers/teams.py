from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import NotFoundError
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.repositories.team_repository import TeamRepository
from app.schemas.integration import IntegrationRead, IntegrationUpsert
from app.schemas.team import MembershipCreate, MembershipRead, TeamCreate, TeamRead, TeamUpdate
from app.services.integration_service import IntegrationService, integration_to_read
from app.services.team_service import TeamService

router = APIRouter(prefix="/teams", tags=["teams"])


@router.get("", response_model=list[TeamRead])
async def list_teams(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[TeamRead]:
    teams = await TeamRepository(db).list_for_user(user.id)
    return [TeamRead.model_validate(t) for t in teams]


@router.post("", response_model=TeamRead, status_code=status.HTTP_201_CREATED)
async def create_team(
    data: TeamCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TeamRead:
    team = await TeamService(db).create_team(user, data)
    return TeamRead.model_validate(team)


@router.get("/{team_id}", response_model=TeamRead)
async def get_team(
    team_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TeamRead:
    await TeamService(db).assert_team_member(user.id, team_id)
    team = await TeamRepository(db).get_team(team_id)
    if not team:
        raise NotFoundError("Team not found")
    return TeamRead.model_validate(team)


@router.patch("/{team_id}", response_model=TeamRead)
async def patch_team(
    team_id: int,
    data: TeamUpdate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TeamRead:
    team = await TeamService(db).update_team(user, team_id, data)
    return TeamRead.model_validate(team)


@router.post("/{team_id}/members", response_model=MembershipRead, status_code=status.HTTP_201_CREATED)
async def add_member(
    team_id: int,
    data: MembershipCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MembershipRead:
    m = await TeamService(db).add_member(user, team_id, data.user_id, data.role)
    return MembershipRead.model_validate(m)


@router.get("/{team_id}/members", response_model=list[MembershipRead])
async def list_members(
    team_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[MembershipRead]:
    await TeamService(db).assert_team_member(user.id, team_id)
    members = await TeamService(db).list_memberships(team_id)
    return [MembershipRead.model_validate(m) for m in members]


@router.put("/{team_id}/integrations/{provider}", response_model=IntegrationRead)
async def upsert_integration(
    team_id: int,
    provider: str,
    data: IntegrationUpsert,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> IntegrationRead:
    row = await IntegrationService(db).upsert(user, team_id, provider, data)
    return IntegrationRead.model_validate(integration_to_read(row))


@router.get("/{team_id}/integrations", response_model=list[IntegrationRead])
async def list_integrations(
    team_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[IntegrationRead]:
    rows = await IntegrationService(db).list(user, team_id)
    return [IntegrationRead.model_validate(integration_to_read(r)) for r in rows]


@router.post("/{team_id}/sync", status_code=status.HTTP_202_ACCEPTED)
async def trigger_sync(
    team_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, str]:
    await TeamService(db).assert_team_manager(user.id, team_id)
    from app.workers.tasks import ingest_team_activity

    ingest_team_activity.delay(team_id)
    return {"status": "queued"}
