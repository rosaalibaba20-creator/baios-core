from datetime import datetime
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from application.use_cases.customer_club import MembershipConsentRequired


MEMBERS_PATH = "/v1/customer-club/members"


class EnrollMemberRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mobile: str = Field(max_length=32)
    first_name: str | None = Field(default=None, max_length=80)
    consent: StrictBool

    @field_validator("first_name")
    @classmethod
    def validate_name(cls, value):
        if value is not None and "\x00" in value:
            raise ValueError("Invalid name")
        return value


class MemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    member_id: UUID
    first_name: str | None
    joined_at: datetime


def register_customer_club_routes(app, club, authorize_write):
    @app.post(MEMBERS_PATH)
    def enroll_member(body: EnrollMemberRequest, request: Request, _actor=Depends(authorize_write)) -> MemberResponse:
        try:
            return MemberResponse.model_validate(
                club.enroll(**body.model_dump(), request_id=request.state.request_id),
            )
        except MembershipConsentRequired as error:
            raise HTTPException(422, detail="membership_consent_required") from error
        except ValueError as error:
            raise HTTPException(422, detail="invalid_mobile") from error
