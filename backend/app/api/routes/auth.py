from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.network import get_client_ip
from app.core.security import create_access_token
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    ConsentOut,
    ConsentUpdateRequest,
    DeleteAccountRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UpdateMeRequest,
    UserOut,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_response(user: User) -> TokenResponse:
    return TokenResponse(access_token=create_access_token(user.id, user.token_version), user=UserOut.model_validate(user))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    return _token_response(auth_service.register_user(db, req))


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = auth_service.authenticate_user(db, req.email, req.password, client_ip=get_client_ip(request))
    return _token_response(user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(req: UpdateMeRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return auth_service.update_profile(db, user, req)


@router.post("/change-password", response_model=TokenResponse)
def change_password(req: ChangePasswordRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    token = auth_service.change_password(db, user, req.current_password, req.new_password)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(req: ForgotPasswordRequest, db: Session = Depends(get_db)):
    dev_token = auth_service.request_password_reset(db, req.email)
    return ForgotPasswordResponse(dev_reset_token=dev_token)


@router.post("/reset-password")
def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)):
    auth_service.reset_password(db, req.token, req.new_password)
    return {"message": "Your password has been reset."}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    auth_service.logout(db, user)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(req: DeleteAccountRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    auth_service.delete_account(db, user, req.password)


@router.get("/me/consent", response_model=ConsentOut)
def get_consent(user: User = Depends(get_current_user)):
    return auth_service.get_consent(user)


@router.put("/me/consent", response_model=ConsentOut)
def update_consent(req: ConsentUpdateRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return auth_service.update_consent(db, user, req)
