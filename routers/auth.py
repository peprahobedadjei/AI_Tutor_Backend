from fastapi import APIRouter, HTTPException
from models.schemas import SignUpRequest, LoginRequest, AuthResponse
from utils.supabase_client import get_supabase, get_supabase_admin

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/signup", response_model=AuthResponse)
async def signup(data: SignUpRequest):
    supabase = get_supabase()
    admin = get_supabase_admin()
    try:
        result = supabase.auth.sign_up({
            "email": data.email,
            "password": data.password,
            "options": {"data": {"full_name": data.full_name}}
        })

        user = result.user
        if not user:
            raise HTTPException(status_code=400, detail="Signup failed. Please try again.")

        # Email verification required — tell Flutter nicely
        if result.session is None:
            return {"verify_email": True, "message": "Check your email for a confirmation link."}

        # Save profile using admin client (bypasses RLS)
        try:
            admin.table("profiles").upsert({
                "id": user.id,
                "full_name": data.full_name,
                "email": data.email
            }).execute()
        except Exception as profile_err:
            print(f"Profile save warning: {profile_err}")

        return AuthResponse(
            access_token=result.session.access_token,
            user_id=user.id,
            full_name=data.full_name,
            email=data.email
        )

    except HTTPException:
        raise
    except Exception as e:
        err = str(e).lower()
        print(f"Signup error: {e}")
        if "already registered" in err or "already exists" in err or "user already" in err:
            raise HTTPException(status_code=400, detail="EMAIL_EXISTS: An account with this email already exists. Please log in.")
        if "password" in err:
            raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
        raise HTTPException(status_code=400, detail=f"Signup failed: {str(e)}")


@router.post("/login", response_model=AuthResponse)
async def login(data: LoginRequest):
    supabase = get_supabase()
    admin = get_supabase_admin()
    try:
        result = supabase.auth.sign_in_with_password({
            "email": data.email,
            "password": data.password
        })
        user = result.user
        full_name = user.user_metadata.get("full_name", "Student") if user.user_metadata else "Student"

        # Upsert profile using admin (bypasses RLS, safe to call anytime)
        try:
            admin.table("profiles").upsert({
                "id": user.id,
                "full_name": full_name,
                "email": user.email
            }).execute()
        except Exception as profile_err:
            print(f"Profile upsert warning: {profile_err}")

        return AuthResponse(
            access_token=result.session.access_token,
            user_id=user.id,
            full_name=full_name,
            email=user.email
        )

    except HTTPException:
        raise
    except Exception as e:
        err = str(e).lower()
        print(f"Login error: {e}")
        if "email not confirmed" in err:
            raise HTTPException(status_code=403, detail="VERIFY_EMAIL: Please verify your email before logging in.")
        if "invalid" in err or "credentials" in err or "wrong" in err:
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        raise HTTPException(status_code=401, detail=f"Login failed: {str(e)}")


@router.post("/logout")
async def logout():
    supabase = get_supabase()
    try:
        supabase.auth.sign_out()
    except Exception:
        pass
    return {"message": "Logged out successfully"}