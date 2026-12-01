
import os
import secrets
import sqlite3
import time
from datetime import datetime, timezone
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from fastapi import FastAPI, UploadFile, File, HTTPException, Header, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from argon2 import PasswordHasher
from email_service import send_admin_otp

from ai_scanner import analyze_product_image
from database import (
    get_company_admin_by_id,
    initialize_database,
    get_product_by_code,
    add_product,
    get_pending_products,
    review_product,
    create_production_batch,
    get_pending_batches,
    get_production_batches,
    review_batch,
    register_company,
    get_company_by_id,
    get_pending_companies,
    review_company,
    submit_catalogue_product,
    get_catalogue_product_by_id,
    get_pending_catalogue_products,
    get_company_catalogue,
    get_approved_catalogue_products,
    review_catalogue_product,
    register_company_admin,
        create_admin_email_otp,
    invalidate_admin_email_otp,
    verify_admin_email_otp,
    hash_admin_otp,
    get_company_admin_by_email,
    record_company_admin_failed_login,
    reset_company_admin_failed_login,
    set_company_admin_pin,
    verify_company_admin_pin,
       reset_company_admin_pin_attempts,
    log_security_event
)


app = FastAPI(
    title="Truth Checker API",
    description="AI-powered product verification system",
    version="1.3.0"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

initialize_database()


# Existing individual product submission model.
class ProductSubmission(BaseModel):
    code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    brand: str | None = None
    expiry: str | None = None
    batch: str | None = None
    manufacturer: str | None = None
    reg_number: str | None = None
    production: str | None = None
    image: str | None = None
    business: str | None = None
    safety: str | None = None


# New secure production batch submission model.
class BatchSubmission(BaseModel):
    catalogue_product_id: str = Field(min_length=1, max_length=100)
    batch: str = Field(min_length=1, max_length=100)
    quantity: int = Field(ge=1, le=10000)
    production: str = Field(min_length=1, max_length=50)
    expiry: str = Field(min_length=1, max_length=50)



class ProductReview(BaseModel):
    approval: str
    review_note: str | None = None


class AdminLogin(BaseModel):
    admin_key: str = Field(min_length=1, max_length=500)
class CompanyAdminPINSetup(BaseModel):
    pin: str = Field(
        min_length=6,
        max_length=6,
        pattern=r"^[0-9]{6}$"
    )

    otp_code: str = Field(
        min_length=6,
        max_length=6,
        pattern=r"^[0-9]{6}$"
    )



class CompanyAdminPINVerification(BaseModel):
    pin: str = Field(
        min_length=6,
        max_length=6,
        pattern=r"^[0-9]{6}$"
    )

class CompanyRegistration(BaseModel):
    business_name: str = Field(min_length=2, max_length=200)
    business_type: str | None = Field(default=None, max_length=100)
    cac_number: str | None = Field(default=None, max_length=100)
    business_address: str | None = Field(default=None, max_length=500)
    country: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    business_phone: str | None = Field(default=None, max_length=50)
    business_email: str = Field(min_length=5, max_length=254)
    owner_name: str | None = Field(default=None, max_length=200)
    owner_email: str | None = Field(default=None, max_length=254)

class CompanyAdminLogin(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)
class CompanyAdminRegistration(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=12, max_length=128)
class AdminEmailOTPVerification(BaseModel):
    admin_id: str = Field(min_length=1, max_length=100)
    code: str = Field(
        min_length=6,
        max_length=6,
        pattern=r"^[0-9]{6}$"
    )
class SensitiveActionOTPVerification(BaseModel):
    code: str = Field(
        min_length=6,
        max_length=6,
        pattern=r"^[0-9]{6}$"
    )

class CatalogueProductSubmission(BaseModel):
    product_name: str = Field(min_length=2, max_length=200)
    brand_name: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=150)
    subcategory: str | None = Field(default=None, max_length=150)
    description: str | None = Field(default=None, max_length=3000)
    image: str | None = None
    manufacturing_location: str | None = Field(default=None, max_length=300)
    nafdac_number: str | None = Field(default=None, max_length=100)
   


# Temporary administrator sessions: eight-hour expiry.
ADMIN_SESSION_COOKIE = "tc_admin_session"
ADMIN_SESSION_SECONDS = 8 * 60 * 60
admin_sessions = {}


def verify_admin_session(request: Request):
    session_token = request.cookies.get(ADMIN_SESSION_COOKIE)

    if not session_token:
        raise HTTPException(
            status_code=401,
            detail="Please log in as administrator."
        )

    expires_at = admin_sessions.get(session_token)

    if expires_at is None or expires_at <= time.time():
        admin_sessions.pop(session_token, None)
        raise HTTPException(
            status_code=401,
            detail="Administrator session expired. Please log in again."
        )

# --------------------------------------------------
# COMPANY ADMINISTRATOR SESSION MANAGEMENT
# --------------------------------------------------

COMPANY_ADMIN_SESSION_COOKIE = "tc_company_admin_session"
COMPANY_ADMIN_SESSION_SECONDS = 8 * 60 * 60

company_admin_sessions = {}


def verify_company_admin_session(request: Request):
    session_token = request.cookies.get(
        COMPANY_ADMIN_SESSION_COOKIE
    )

    if not session_token:
        raise HTTPException(
            status_code=401,
            detail="Please log in as a company administrator."
        )

    session = company_admin_sessions.get(session_token)

    if not session or session["expires_at"] <= time.time():
        company_admin_sessions.pop(session_token, None)

        raise HTTPException(
            status_code=401,
            detail="Company administrator session expired. Please log in again."
        )

    try:
        admin = get_company_admin_by_id(session["admin_id"])
    except Exception:
        company_admin_sessions.pop(session_token, None)
        raise HTTPException(status_code=503, detail="Administrator status could not be verified. Please try again.")

    if (not admin or admin["company_id"] != session["company_id"] or admin["status"] != "ACTIVE" or not admin["email_verified"] or admin["company_status"] != "APPROVED"):
        company_admin_sessions.pop(session_token, None)
        raise HTTPException(status_code=403, detail="Your administrator account or company is no longer eligible. Please contact Truth Checker support.")

    return {
        "admin_id": session["admin_id"],
        "company_id": session["company_id"]
    }
def verify_admin_key(admin_key):
    configured_key = os.getenv("TRUTH_CHECKER_ADMIN_KEY")

    if not configured_key:
        raise HTTPException(
            status_code=503,
            detail="Admin access is not configured on this server."
        )

    if not admin_key or not secrets.compare_digest(
        admin_key,
        configured_key
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid admin key."
        )

    configured_key = os.getenv("TRUTH_CHECKER_ADMIN_KEY")

    if not configured_key:
        raise HTTPException(
            status_code=503,
            detail="Admin access is not configured on this server."
        )

    if not admin_key or not secrets.compare_digest(
        admin_key,
        configured_key
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid admin key."
        )



# --------------------------------------------------
# ADMIN: LOGIN, LOGOUT AND SESSION
# --------------------------------------------------

ADMIN_COOKIE_SECURE = (
    os.getenv("TRUTH_CHECKER_COOKIE_SECURE", "false").lower() == "true"
)


@app.post("/admin/login")
def admin_login(login: AdminLogin, response: Response):
    verify_admin_key(login.admin_key)

    session_token = secrets.token_urlsafe(48)

    admin_sessions[session_token] = (
        time.time() + ADMIN_SESSION_SECONDS
    )

    response.set_cookie(
        key=ADMIN_SESSION_COOKIE,
        value=session_token,
        max_age=ADMIN_SESSION_SECONDS,
        httponly=True,
        secure=ADMIN_COOKIE_SECURE,
        samesite="strict",
        path="/"
    )

    return {
        "status": "success",
        "message": "Administrator login successful.",
        "expires_in": ADMIN_SESSION_SECONDS
    }


@app.get("/admin/session")
def admin_session(request: Request):
    verify_admin_session(request)

    return {
        "status": "success",
        "authenticated": True
    }


@app.post("/admin/logout")
def admin_logout(request: Request, response: Response):
    session_token = request.cookies.get(ADMIN_SESSION_COOKIE)

    if session_token:
        admin_sessions.pop(session_token, None)

    response.delete_cookie(
        key=ADMIN_SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=ADMIN_COOKIE_SECURE,
        samesite="strict"
    )

    return {
        "status": "success",
        "message": "Administrator logged out."
    }

    return {
        "message": "Truth Checker backend is running!",
        "status": "success"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "application": "Truth Checker"
    }


# --------------------------------------------------
# COMPANY REGISTRATION
# --------------------------------------------------

@app.post("/companies/register", status_code=201)
def submit_company_registration(submission: CompanyRegistration):
    company_data = submission.model_dump()

    company_data["business_name"] = (
        company_data["business_name"].strip()
    )

    company_data["business_email"] = (
        company_data["business_email"].strip().lower()
    )

    if (
        "@" not in company_data["business_email"]
        or "." not in company_data["business_email"].split("@")[-1]
    ):
        raise HTTPException(
            status_code=400,
            detail="Please provide a valid business email address."
        )

    try:
        company = register_company(company_data)

        return {
            "status": "success",
            "message": (
                "Company application submitted. "
                "It is awaiting independent review."
            ),
            "company": company
        }

    except Exception as error:
        print("Company registration error:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Company registration failed."
        )



@app.post("/companies/admins/setup-pin")
def setup_company_admin_pin(
    submission: CompanyAdminPINSetup,
    request: Request
):
    session = verify_company_admin_session(request)

    session_token = request.cookies.get(COMPANY_ADMIN_SESSION_COOKIE)
    active_session = company_admin_sessions.get(session_token)

    admin = get_company_admin_by_id(session["admin_id"])

    if not admin:
        raise HTTPException(
            status_code=401,
            detail="Administrator account could not be verified."
        )

    if admin["company_id"] != session["company_id"]:
        raise HTTPException(
            status_code=403,
            detail="Administrator session does not match the account."
        )

    # PIN setup is permitted only once.
    if admin["pin_configured"]:
        raise HTTPException(
            status_code=409,
            detail="A security PIN is already configured for this account."
        )

    # Require a recent PIN setup OTP request.
    otp_requested_at = (
        active_session.get("pin_setup_otp_requested_at")
        if active_session else None
    )

    otp_request_age = (
        time.time() - otp_requested_at
        if isinstance(otp_requested_at, (int, float))
        else None
    )

    if (
        otp_request_age is None
        or otp_request_age < 0
        or otp_request_age > 600
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Please request a new PIN setup email code. "
                "The request is valid for 10 minutes."
            )
        )

    try:
        otp_valid = verify_admin_email_otp(
            admin["id"],
            submission.otp_code,
            purpose="SENSITIVE_ACTION"
        )

        if not otp_valid:
            log_security_event(
                admin["id"],
                admin["company_id"],
                "PIN_SETUP",
                "FAILED",
                "PIN setup rejected because the OTP was invalid, expired, or already used."
            )

            raise HTTPException(
                status_code=400,
                detail="Invalid, expired, or already-used security code."
            )

        set_company_admin_pin(
            admin["id"],
            submission.pin
        )

        # Consume the setup request authorization.
        active_session.pop("pin_setup_otp_requested_at", None)

        log_security_event(
            admin["id"],
            admin["company_id"],
            "PIN_SETUP",
            "SUCCESS",
            "Administrator security PIN was configured successfully."
        )

        return {
            "status": "success",
            "message": "Your security PIN has been configured successfully."
        }

    except HTTPException:
        raise

    except ValueError as error:
        log_security_event(
            admin["id"],
            admin["company_id"],
            "PIN_SETUP",
            "FAILED",
            "PIN setup could not be completed because the submitted data or account state was invalid."
        )

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        log_security_event(
            admin["id"],
            admin["company_id"],
            "PIN_SETUP",
            "FAILED",
            "An unexpected error occurred during PIN setup."
        )

        raise HTTPException(
            status_code=500,
            detail="PIN setup failed. Please try again."
        )




@app.post("/companies/admins/verify-pin")
def verify_company_admin_pin_endpoint(
    submission: CompanyAdminPINVerification,
    request: Request
):
    # Require an authenticated administrator session.
    session = verify_company_admin_session(request)
    session_token = request.cookies.get(COMPANY_ADMIN_SESSION_COOKIE)
    admin = get_company_admin_by_id(session["admin_id"])

    if not admin:
        raise HTTPException(
            status_code=401,
            detail="Administrator account could not be verified."
        )

    if admin["company_id"] != session["company_id"]:
        log_security_event(
            admin["id"],
            admin["company_id"],
            "PIN_VERIFICATION",
            "BLOCKED",
            "Administrator session did not match the account."
        )

        raise HTTPException(
            status_code=403,
            detail="Administrator session does not match the account."
        )

    if (
        admin["status"] != "ACTIVE"
        or not admin["email_verified"]
        or admin["company_status"] != "APPROVED"
    ):
        log_security_event(
            admin["id"],
            admin["company_id"],
            "PIN_VERIFICATION",
            "BLOCKED",
            "Administrator account was not eligible for PIN verification."
        )

        raise HTTPException(
            status_code=403,
            detail="Your administrator account is not eligible for this action."
        )

    try:
        pin_result = verify_company_admin_pin(
            admin["id"],
            submission.pin
        )

        if pin_result == "LOCKED":
            log_security_event(
                admin["id"],
                admin["company_id"],
                "PIN_VERIFICATION",
                "BLOCKED",
                "PIN verification was blocked by the account lockout."
            )

            raise HTTPException(
                status_code=423,
                detail="PIN verification is temporarily locked. Please try again after 15 minutes."
            )

        if pin_result is not True:
            log_security_event(
                admin["id"],
                admin["company_id"],
                "PIN_VERIFICATION",
                "FAILED",
                "Administrator PIN verification was unsuccessful."
            )

            raise HTTPException(
                status_code=401,
                detail="Incorrect PIN or PIN verification is unavailable."
            )

        active_session = company_admin_sessions.get(session_token)

        if not active_session:
            raise HTTPException(
                status_code=401,
                detail="Your session has expired. Please log in again."
            )

        active_session["pin_verified_at"] = time.time()
        active_session.pop("sensitive_action_otp_verified_at", None)

        log_security_event(
            admin["id"],
            admin["company_id"],
            "PIN_VERIFICATION",
            "SUCCESS",
            "Administrator PIN verification succeeded."
        )

        return {
            "status": "success",
            "message": "PIN verified successfully."
        }

    except HTTPException:
        raise

    except ValueError:
        log_security_event(
            admin["id"],
            admin["company_id"],
            "PIN_VERIFICATION",
            "BLOCKED",
            "PIN verification could not proceed because of a security restriction."
        )

        raise HTTPException(
            status_code=400,
            detail="PIN verification could not be completed."
        )

    except Exception:
        log_security_event(
            admin["id"],
            admin["company_id"],
            "PIN_VERIFICATION",
            "FAILED",
            "An unexpected PIN verification error occurred."
        )

        raise HTTPException(
            status_code=500,
            detail="PIN verification failed. Please try again."
        )


# --------------------------------------------------
# COMPANY ADMINISTRATOR REGISTRATION
# --------------------------------------------------

@app.post("/companies/{company_id}/admins/register", status_code=201)
def register_company_administrator(
    company_id: str,
    submission: CompanyAdminRegistration
):
    company = get_company_by_id(company_id)

    if company is None:
        raise HTTPException(
            status_code=404,
            detail="Company not found."
        )

    if company["status"] != "APPROVED":
        raise HTTPException(
            status_code=403,
            detail="Company must be approved before administrator registration."
        )

    admin_email = submission.email.strip().lower()

    if (
        "@" not in admin_email
        or "." not in admin_email.split("@")[-1]
    ):
        raise HTTPException(
            status_code=400,
            detail="Please provide a valid email address."
        )

    registered_email = (
        company.get("owner_email")
        or company.get("business_email")
        or ""
    ).strip().lower()

    if admin_email != registered_email:
        raise HTTPException(
            status_code=403,
            detail="Use the registered company owner's email address."
        )

    # Resend's test sender can only deliver to the account email.
    sender = os.getenv("RESEND_FROM_EMAIL", "onboarding@resend.dev")
    test_email = os.getenv("RESEND_TEST_EMAIL", "").strip().lower()

    if sender == "onboarding@resend.dev" and admin_email != test_email:
        raise HTTPException(
            status_code=503,
            detail="Email delivery to this address requires a verified sending domain."
        )

    password_hash = PasswordHasher().hash(submission.password)

    try:
        admin = register_company_admin(
            company_id,
            submission.full_name.strip(),
            admin_email,
            password_hash
        )

        otp_code = create_admin_email_otp(admin["id"])

        send_admin_otp(admin_email, otp_code)

        return {
            "status": "success",
            "message": "Administrator registered. Check your email for the verification code.",
            "admin_id": admin["id"],
            "email": admin_email,
            "account_status": admin["status"]
        }

    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="An administrator account with this email already exists."
        )

    except ValueError as error:
        message = str(error)

        if "limit reached" in message.lower():
            raise HTTPException(
                status_code=429,
                detail=message
            )

        raise HTTPException(
            status_code=400,
            detail=message
        )

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Administrator registration or email delivery failed. Please contact support."
        )

@app.post("/companies/admins/verify-email")
def verify_company_admin_email(
    submission: AdminEmailOTPVerification
):
    try:
        verified = verify_admin_email_otp(
            submission.admin_id,
            submission.code,
            purpose="EMAIL_VERIFICATION"
        )

        if not verified:
            log_security_event(
                submission.admin_id,
                None,
                "EMAIL_OTP_VERIFICATION",
                "FAILED",
                "Administrator email verification code was invalid, expired, or already used."
            )

            raise HTTPException(
                status_code=400,
                detail="Invalid, expired, or already-used verification code."
            )

        log_security_event(
            submission.admin_id,
            None,
            "EMAIL_OTP_VERIFICATION",
            "SUCCESS",
            "Administrator email address was successfully verified."
        )

        return {
            "status": "success",
            "message": "Administrator email verified successfully."
        }

    except HTTPException:
        raise

    except Exception:
        log_security_event(
            submission.admin_id,
            None,
            "EMAIL_OTP_VERIFICATION",
            "FAILED",
            "An error occurred during administrator email verification."
        )

        raise HTTPException(
            status_code=500,
            detail="Email verification failed."
        )



# --------------------------------------------------
# COMPANY ADMINISTRATOR LOGIN, SESSION AND LOGOUT
# --------------------------------------------------


@app.post("/companies/admins/login")
def company_admin_login(
    login: CompanyAdminLogin,
    response: Response
):
    admin = get_company_admin_by_email(
        login.email.strip().lower()
    )

    # Use a generic response so we do not reveal whether an email exists.
    if not admin:
        log_security_event(
            None,
            None,
            "ADMIN_LOGIN",
            "FAILED",
            "Login attempt used an unregistered administrator email."
        )

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    # Check whether the account is temporarily locked.
    if admin["locked_until"]:
        locked_until = datetime.fromisoformat(
            admin["locked_until"]
        )

        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(
                tzinfo=timezone.utc
            )

        if locked_until > datetime.now(timezone.utc):
            log_security_event(
                admin["id"],
                admin["company_id"],
                "ADMIN_LOGIN",
                "BLOCKED",
                "Login blocked because the administrator account is temporarily locked."
            )

            raise HTTPException(
                status_code=423,
                detail="Account temporarily locked. Please try again later."
            )

    # The company and administrator must both be approved and active.
    if (
        admin["status"] != "ACTIVE"
        or not admin["email_verified"]
        or admin["company_status"] != "APPROVED"
    ):
        log_security_event(
            admin["id"],
            admin["company_id"],
            "ADMIN_LOGIN",
            "BLOCKED",
            "Login blocked because the administrator or company is not approved and active."
        )

        raise HTTPException(
            status_code=403,
            detail="Your administrator account is not yet active."
        )

    # Verify the submitted password against its stored Argon2 hash.
    try:
        password_is_valid = PasswordHasher().verify(
            admin["password_hash"],
            login.password
        )

    except (VerifyMismatchError, InvalidHashError):
        password_is_valid = False

    if not password_is_valid:
        record_company_admin_failed_login(admin["id"])

        log_security_event(
            admin["id"],
            admin["company_id"],
            "ADMIN_LOGIN",
            "FAILED",
            "Administrator login failed because the password was incorrect."
        )

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    # Reset failed attempts after successful authentication.
    reset_company_admin_failed_login(admin["id"])

    # Create a separate company administrator session.
    session_token = secrets.token_urlsafe(48)

    company_admin_sessions[session_token] = {
        "admin_id": admin["id"],
        "company_id": admin["company_id"],
        "expires_at": (
            time.time() + COMPANY_ADMIN_SESSION_SECONDS
        )
    }

    response.set_cookie(
        key=COMPANY_ADMIN_SESSION_COOKIE,
        value=session_token,
        max_age=COMPANY_ADMIN_SESSION_SECONDS,
        httponly=True,
        secure=ADMIN_COOKIE_SECURE,
        samesite="strict",
        path="/"
    )

    log_security_event(
        admin["id"],
        admin["company_id"],
        "ADMIN_LOGIN",
        "SUCCESS",
        "Administrator logged in successfully."
    )

    return {
        "status": "success",
        "message": "Company administrator login successful.",
        "admin": {
            "id": admin["id"],
            "company_id": admin["company_id"],
            "full_name": admin["full_name"],
            "email": admin["email"]
        },
        "expires_in": COMPANY_ADMIN_SESSION_SECONDS
    }



@app.get("/companies/admins/session")
def company_admin_session(request: Request):
    session = verify_company_admin_session(request)

    admin = get_company_admin_by_id(session["admin_id"])

    if not admin:
        raise HTTPException(
            status_code=401,
            detail="Administrator account could not be verified."
        )

    return {
        "status": "success",
        "authenticated": True,
        "admin_id": session["admin_id"],
        "company_id": session["company_id"],
        "full_name": admin["full_name"],
        "email": admin["email"],
        "pin_configured": bool(admin["pin_configured"])
    }


@app.post("/companies/admins/catalogue-products", status_code=201)
def submit_company_catalogue_product(
    submission: CatalogueProductSubmission,
    request: Request
):
    # Require an authenticated company administrator.
    session = verify_company_admin_session(request)

    product_data = submission.model_dump()

    product_data["product_name"] = (
        product_data["product_name"].strip()
    )

    if not product_data["product_name"]:
        raise HTTPException(
            status_code=400,
            detail="Please provide a valid product name."
        )

    try:
        # The company ID comes from the authenticated session.
        product = submit_catalogue_product(
            session["company_id"],
            product_data
        )

        return {
            "status": "success",
            "message": (
                "Product catalogue submission received. "
                "It is awaiting independent Truth Checker review."
            ),
            "product": product
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("Catalogue product submission error:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Product catalogue submission failed."
        )

@app.get("/companies/admins/catalogue-products")
def company_admin_approved_catalogue_products(request: Request):
    # Require an authenticated company administrator.
    session = verify_company_admin_session(request)

    # Return only approved products belonging to this administrator's company.
    products = get_approved_catalogue_products(
        session["company_id"]
    )

    return {
        "status": "success",
        "products": products
    }

@app.post("/companies/admins/logout")
def company_admin_logout(
    request: Request,
    response: Response
):
    session_token = request.cookies.get(
        COMPANY_ADMIN_SESSION_COOKIE
    )

    if session_token:
        company_admin_sessions.pop(session_token, None)

    response.delete_cookie(
        key=COMPANY_ADMIN_SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=ADMIN_COOKIE_SECURE,
        samesite="strict"
    )

    return {
        "status": "success",
        "message": "Company administrator logged out."
    }


@app.post("/companies/admins/request-sensitive-action-otp")
def request_sensitive_action_otp(request: Request):
    # Require an authenticated company administrator.
    session = verify_company_admin_session(request)
    session_token = request.cookies.get(COMPANY_ADMIN_SESSION_COOKIE)
    active_session = company_admin_sessions.get(session_token)

    pin_verified_at = (
        active_session.get("pin_verified_at")
        if active_session else None
    )

    pin_age = (
        time.time() - pin_verified_at
        if isinstance(pin_verified_at, (int, float))
        else None
    )

    if pin_age is None or pin_age < 0 or pin_age > 300:
        log_security_event(
            session["admin_id"],
            session["company_id"],
            "SENSITIVE_ACTION_OTP_REQUEST",
            "BLOCKED",
            "OTP request blocked because recent PIN verification was missing or expired."
        )

        raise HTTPException(
            status_code=403,
            detail="Please verify your administrator PIN before requesting an OTP. PIN verification is valid for five minutes."
        )
    # Retrieve the administrator using the ID from their session.
    admin = get_company_admin_by_id(session["admin_id"])

    if not admin:
        raise HTTPException(
            status_code=401,
            detail="Administrator account could not be verified."
        )

    if admin["company_id"] != session["company_id"]:
        raise HTTPException(
            status_code=403,
            detail="Administrator session does not match the account."
        )

    if (
        admin["status"] != "ACTIVE"
        or not admin["email_verified"]
        or admin["company_status"] != "APPROVED"
    ):
        log_security_event(
            admin["id"],
            admin["company_id"],
            "SENSITIVE_ACTION_OTP_REQUEST",
            "BLOCKED",
            "Administrator account was not eligible for OTP request."
        )

        raise HTTPException(
            status_code=403,
            detail="Your administrator account is not eligible for this action."
        )

    # Consume PIN verification so it cannot authorize another OTP request.
    active_session.pop("pin_verified_at", None)

    # Clear any previous sensitive-action authorization.
    active_session.pop("sensitive_action_otp_requested_at", None)
    active_session.pop("sensitive_action_otp_verified_at", None)

    otp_created = False

    try:
        otp_code = create_admin_email_otp(
            admin["id"],
            purpose="SENSITIVE_ACTION"
        )
        otp_created = True

        send_admin_otp(
            admin["email"],
            otp_code,
            purpose="SENSITIVE_ACTION"
        )
        active_session["sensitive_action_otp_requested_at"] = time.time()

        log_security_event(
            admin["id"],
            admin["company_id"],
            "SENSITIVE_ACTION_OTP_REQUEST",
            "SUCCESS",
            "Security confirmation OTP was sent to the registered email."
        )

        return {
            "status": "success",
            "message": (
                "Security confirmation code sent to your registered "
                "administrator email. It expires in 10 minutes."
            )
        }

    except ValueError as error:
        message = str(error)

        if otp_created:
            try:
                invalidate_admin_email_otp(
                    admin["id"],
                    purpose="SENSITIVE_ACTION"
                )
            except Exception:
                pass

        if "limit reached" in message.lower():
            log_security_event(
                admin["id"],
                admin["company_id"],
                "SENSITIVE_ACTION_OTP_REQUEST",
                "BLOCKED",
                "OTP request was blocked by the rate limit."
            )

            raise HTTPException(
                status_code=429,
                detail=message
            )

        log_security_event(
            admin["id"],
            admin["company_id"],
            "SENSITIVE_ACTION_OTP_REQUEST",
            "FAILED",
            "OTP request could not be completed."
        )

        raise HTTPException(
            status_code=400,
            detail=message
        )

    except Exception:
        if otp_created:
            try:
                invalidate_admin_email_otp(
                    admin["id"],
                    purpose="SENSITIVE_ACTION"
                )
            except Exception:
                pass

        log_security_event(
            admin["id"],
            admin["company_id"],
            "SENSITIVE_ACTION_OTP_REQUEST",
            "FAILED",
            "Security confirmation email could not be sent."
        )

        raise HTTPException(
            status_code=502,
            detail="Security confirmation email could not be sent. Please try again later."
        )


# --------------------------------------------------
# FIRST-TIME ADMINISTRATOR PIN SETUP OTP
# --------------------------------------------------

@app.post("/companies/admins/request-pin-setup-otp")
def request_company_admin_pin_setup_otp(request: Request):
    session = verify_company_admin_session(request)

    session_token = request.cookies.get(COMPANY_ADMIN_SESSION_COOKIE)
    active_session = company_admin_sessions.get(session_token)

    admin = get_company_admin_by_id(session["admin_id"])

    if not admin:
        raise HTTPException(
            status_code=401,
            detail="Administrator account could not be verified."
        )

    if admin["company_id"] != session["company_id"]:
        raise HTTPException(
            status_code=403,
            detail="Administrator session does not match the account."
        )

    if admin["pin_configured"]:
        raise HTTPException(
            status_code=409,
            detail="A security PIN is already configured for this account."
        )

    # Clear any previous setup authorization.
    active_session.pop("pin_setup_otp_requested_at", None)

    otp_created = False

    try:
        otp_code = create_admin_email_otp(
            admin["id"],
            purpose="SENSITIVE_ACTION"
        )
        otp_created = True

        send_admin_otp(
            admin["email"],
            otp_code,
            purpose="SENSITIVE_ACTION"
        )

        active_session["pin_setup_otp_requested_at"] = time.time()

        log_security_event(
            admin["id"],
            admin["company_id"],
            "PIN_SETUP_OTP_REQUEST",
            "SUCCESS",
            "First-time PIN setup OTP sent to the registered email."
        )

        return {
            "status": "success",
            "message": (
                "PIN setup verification code sent to your registered "
                "email. It expires in 10 minutes."
            )
        }

    except ValueError as error:
        if otp_created:
            try:
                invalidate_admin_email_otp(
                    admin["id"],
                    purpose="SENSITIVE_ACTION"
                )
            except Exception:
                pass

        message = str(error)

        log_security_event(
            admin["id"],
            admin["company_id"],
            "PIN_SETUP_OTP_REQUEST",
            "FAILED",
            "First-time PIN setup OTP request was rejected."
        )

        status_code = 429 if "limit reached" in message.lower() else 400

        raise HTTPException(
            status_code=status_code,
            detail=message
        )

    except Exception:
        if otp_created:
            try:
                invalidate_admin_email_otp(
                    admin["id"],
                    purpose="SENSITIVE_ACTION"
                )
            except Exception:
                pass

        log_security_event(
            admin["id"],
            admin["company_id"],
            "PIN_SETUP_OTP_REQUEST",
            "FAILED",
            "First-time PIN setup email could not be sent."
        )

        raise HTTPException(
            status_code=502,
            detail="PIN setup email could not be sent. Please try again later."
        )

# --------------------------------------------------
# SENSITIVE ACTION OTP VERIFICATION
# --------------------------------------------------

@app.post("/companies/admins/verify-sensitive-action-otp")
def verify_sensitive_action_otp(
    request: Request,
    submission: SensitiveActionOTPVerification
):
    session = verify_company_admin_session(request)

    session_token = request.cookies.get(COMPANY_ADMIN_SESSION_COOKIE)
    active_session = company_admin_sessions.get(session_token)

    if not active_session:
        raise HTTPException(
            status_code=401,
            detail="Your administrator session has expired."
        )

    requested_at = active_session.get(
        "sensitive_action_otp_requested_at"
    )

    otp_age = (
        time.time() - requested_at
        if isinstance(requested_at, (int, float))
        else None
    )

    if otp_age is None or otp_age < 0 or otp_age > 600:
        active_session.pop(
            "sensitive_action_otp_requested_at",
            None
        )

        log_security_event(
            session["admin_id"],
            session["company_id"],
            "SENSITIVE_ACTION_OTP_VERIFY",
            "BLOCKED",
            "OTP verification failed because the request expired."
        )

        raise HTTPException(
            status_code=403,
            detail="Your OTP request has expired. Verify your PIN and request a new code."
        )

    try:
        otp_valid = verify_admin_email_otp(
            session["admin_id"],
            submission.code,
            purpose="SENSITIVE_ACTION"
        )

    except Exception:
        log_security_event(
            session["admin_id"],
            session["company_id"],
            "SENSITIVE_ACTION_OTP_VERIFY",
            "FAILED",
            "An error occurred during OTP verification."
        )

        raise HTTPException(
            status_code=500,
            detail="OTP verification could not be completed."
        )

    if not otp_valid:
        log_security_event(
            session["admin_id"],
            session["company_id"],
            "SENSITIVE_ACTION_OTP_VERIFY",
            "FAILED",
            "The submitted security confirmation code was invalid."
        )

        raise HTTPException(
            status_code=400,
            detail="Invalid or expired OTP."
        )

    active_session.pop(
        "sensitive_action_otp_requested_at",
        None
    )

    active_session["sensitive_action_otp_verified_at"] = time.time()

    log_security_event(
        session["admin_id"],
        session["company_id"],
        "SENSITIVE_ACTION_OTP_VERIFY",
        "SUCCESS",
        "Sensitive action OTP was successfully verified."
    )

    return {
        "status": "success",
        "message": "Security confirmation successful."
    }
# --------------------------------------------------
# INDIVIDUAL PRODUCT REGISTRATION
# --------------------------------------------------

@app.post("/products", status_code=201)
def submit_product(submission: ProductSubmission):
    product_data = submission.model_dump()

    if not product_data["code"].strip():
        raise HTTPException(
            status_code=400,
            detail="Product code cannot be empty."
        )

    if not product_data["name"].strip():
        raise HTTPException(
            status_code=400,
            detail="Product name cannot be empty."
        )

    try:
        product = add_product(product_data)

        return {
            "status": "success",
            "message": "Product submitted successfully. It is awaiting admin approval.",
            "product": product
        }

    except Exception as error:
        if "UNIQUE constraint failed" in str(error):
            raise HTTPException(
                status_code=409,
                detail="This product code has already been submitted."
            )

        raise HTTPException(
            status_code=500,
            detail="Product submission failed."
        )


# --------------------------------------------------
# PRODUCTION BATCH REGISTRATION
# --------------------------------------------------

@app.post("/batches", status_code=201)
def submit_batch(request: Request, submission: BatchSubmission):
    # Require an authenticated company administrator.
    session = verify_company_admin_session(request)

    session_token = request.cookies.get(COMPANY_ADMIN_SESSION_COOKIE)
    active_session = company_admin_sessions.get(session_token)

    if not active_session:
        raise HTTPException(
            status_code=401,
            detail="Your administrator session is invalid. Please log in again."
        )

    # Require a recently verified sensitive-action email OTP.
    verified_at = active_session.get(
        "sensitive_action_otp_verified_at"
    )

    authorization_age = (
        time.time() - verified_at
        if isinstance(verified_at, (int, float))
        else None
    )

    if (
        authorization_age is None
        or authorization_age < 0
        or authorization_age > 300
    ):
        active_session.pop(
            "sensitive_action_otp_verified_at",
            None
        )

        log_security_event(
            session["admin_id"],
            session["company_id"],
            "BATCH_CREATION",
            "BLOCKED",
            "Missing or expired sensitive-action OTP authorization."
        )

        raise HTTPException(
            status_code=403,
            detail=(
                "Batch creation requires a fresh PIN verification "
                "and email OTP. Please verify again."
            )
        )

    # Consume the authorization before creating the batch.
    # The same OTP authorization cannot create another batch.
    active_session.pop(
        "sensitive_action_otp_verified_at",
        None
    )

    batch_data = submission.model_dump()

    try:
        result = create_production_batch(
            batch_data,
            session["company_id"]
        )

    except ValueError as error:
        log_security_event(
            session["admin_id"],
            session["company_id"],
            "BATCH_CREATION",
            "FAILED",
            str(error)
        )

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except sqlite3.IntegrityError:
        log_security_event(
            session["admin_id"],
            session["company_id"],
            "BATCH_CREATION",
            "FAILED",
            "Database conflict during batch creation."
        )

        raise HTTPException(
            status_code=409,
            detail=(
                "A database conflict occurred while creating "
                "the batch. Please try again."
            )
        )

    except Exception as error:
        print("Batch creation error:", repr(error))

        log_security_event(
            session["admin_id"],
            session["company_id"],
            "BATCH_CREATION",
            "FAILED",
            "Unexpected error during batch creation."
        )

        raise HTTPException(
            status_code=500,
            detail="Production batch creation failed."
        )

    # Record the successful batch creation.
    try:
        log_security_event(
            session["admin_id"],
            session["company_id"],
            "BATCH_CREATION",
            "SUCCESS",
            (
                f"Batch {result['batch_id']} created with "
                f"{result['quantity']} product codes."
            )
        )
    except Exception as audit_error:
        print("Batch audit logging error:", repr(audit_error))

    return {
        "status": "success",
        "message": (
            f"Production batch created successfully. "
            f"{result['quantity']} unique product codes generated. "
            "The batch is awaiting independent Truth Checker approval."
        ),
        "batch_id": result["batch_id"],
        "catalogue_product_id": result["catalogue_product_id"],
        "quantity": result["quantity"],
        "approval": result["status"],
        "generated_codes": result["generated_codes"]
    }


# --------------------------------------------------
# CENTRAL PRODUCT CODE LOOKUP
# --------------------------------------------------

@app.get("/products/{code}")
def lookup_product(code: str):
    if not code.strip():
        raise HTTPException(
            status_code=400,
            detail="Please provide a product code."
        )

    product = get_product_by_code(code)

    if product is None:
        return {
            "status": "success",
            "registered": False,
            "approval": None,
            "message": "This product code is not registered in the Truth Checker database.",
            "product": None
        }

    if product["approval"] == "PENDING":
        return {
            "status": "success",
            "registered": False,
            "approval": "PENDING",
            "message": "This product has been submitted but is awaiting approval.",
            "product": product
        }

    if product["approval"] == "REJECTED":
        return {
            "status": "success",
            "registered": False,
            "approval": "REJECTED",
            "message": "This product submission was rejected.",
            "product": product
        }

    return {
        "status": "success",
        "registered": True,
        "approval": "APPROVED",
        "message": "Approved product record found. This does not prove the physical item is genuine.",
        "product": product
    }


# --------------------------------------------------

# --------------------------------------------------
# ADMIN: COMPANY APPLICATION REVIEW
# --------------------------------------------------

@app.get("/admin/companies/pending")
def pending_companies(request: Request):
    verify_admin_session(request)

    return {
        "status": "success",
        "companies": get_pending_companies()
    }
# --------------------------------------------------
# ADMIN: INDIVIDUAL PRODUCT REVIEW
# --------------------------------------------------

@app.get("/admin/products/pending")
def pending_products(request: Request):
    verify_admin_session(request)

    return {
        "status": "success",
        "products": get_pending_products()
    }


@app.patch("/admin/products/{code}/review")
def admin_review_product(
    code: str,
    review: ProductReview,
    request: Request
):
    verify_admin_session(request)

    approval = review.approval.strip().upper()

    if approval not in ("APPROVED", "REJECTED"):
        raise HTTPException(
            status_code=400,
            detail="Approval must be APPROVED or REJECTED."
        )

    product = review_product(
        code,
        approval,
        review.review_note
    )

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Product not found, already reviewed, or belongs to a production batch."
        )

    return {
        "status": "success",
        "message": f"Product {approval.lower()} successfully.",
        "product": product
    }


# --------------------------------------------------
# ADMIN: COMPANY APPROVAL AND REJECTION
# --------------------------------------------------

@app.patch("/admin/companies/{company_id}/review")
def admin_review_company(
    company_id: str,
    review: ProductReview,
    request: Request
):
    verify_admin_session(request)

    decision = review.approval.strip().upper()

    if decision not in ("APPROVED", "REJECTED"):
        raise HTTPException(
            status_code=400,
            detail="Decision must be APPROVED or REJECTED."
        )

    company = review_company(company_id, decision)

    if company is None:
        raise HTTPException(
            status_code=404,
            detail="Company not found or already reviewed."
        )

    return {
        "status": "success",
        "message": f"Company {decision.lower()} successfully.",
        "company": company
    }
# --------------------------------------------------
# ADMIN: PENDING PRODUCT CATALOGUE REVIEW
# --------------------------------------------------

@app.get("/admin/catalogue-products/pending")
def pending_catalogue_products(request: Request):
    verify_admin_session(request)

    return {
        "status": "success",
        "products": get_pending_catalogue_products()
    }
# --------------------------------------------------
# ADMIN: PRODUCT CATALOGUE APPROVAL AND REJECTION
# --------------------------------------------------

@app.patch("/admin/catalogue-products/{product_id}/review")
def admin_review_catalogue_product(
    product_id: str,
    review: ProductReview,
    request: Request
):
    verify_admin_session(request)

    decision = review.approval.strip().upper()

    if decision not in ("APPROVED", "REJECTED"):
        raise HTTPException(
            status_code=400,
            detail="Decision must be APPROVED or REJECTED."
        )

    try:
        product = review_catalogue_product(
            product_id,
            decision,
            reviewer_id="TRUTH_CHECKER_ADMIN",
            review_note=review.review_note
        )

        if product is None:
            raise HTTPException(
                status_code=404,
                detail="Product not found or already reviewed."
            )

        return {
            "status": "success",
            "message": f"Product {decision.lower()} successfully.",
            "product": product
        }

    except HTTPException:
        raise

    except Exception as error:
        print("Catalogue product review error:", repr(error))
        raise HTTPException(
            status_code=500,
            detail="Product review failed."
        )
# --------------------------------------------------
# ADMIN: PRODUCTION BATCH REVIEW
# --------------------------------------------------

@app.get("/admin/batches")
def admin_batches(request: Request):
    verify_admin_session(request)

    return {
        "status": "success",
        "batches": get_production_batches()
    }


@app.get("/admin/batches/pending")
def pending_batches(request: Request):
    verify_admin_session(request)

    return {
        "status": "success",
        "batches": get_pending_batches()
    }


@app.patch("/admin/batches/{batch_id}/review")
def admin_review_batch(
    batch_id: str,
    review: ProductReview,
    request: Request
):
    verify_admin_session(request)

    approval = review.approval.strip().upper()

    if approval not in ("APPROVED", "REJECTED"):
        raise HTTPException(
            status_code=400,
            detail="Approval must be APPROVED or REJECTED."
        )

    batch = review_batch(
        batch_id,
        approval,
        review.review_note
    )

    if batch is None:
        raise HTTPException(
            status_code=404,
            detail="Batch not found or it has already been reviewed."
        )

    return {
        "status": "success",
        "message": f"Production batch {approval.lower()} successfully.",
        "batch": batch
    }

# EXISTING AI IMAGE SCANNER
# --------------------------------------------------

@app.post("/scan")
async def scan_product(
    file: UploadFile = File(...),
    reference_file: UploadFile | None = File(None)
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a valid product image."
        )

    image_bytes = await file.read()

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="The product image is empty."
        )

    reference_bytes = None

    if reference_file is not None:
        if not reference_file.content_type or not reference_file.content_type.startswith("image/"):
            raise HTTPException(
                status_code=400,
                detail="Please upload a valid reference image."
            )

        reference_bytes = await reference_file.read()

        if not reference_bytes:
            raise HTTPException(
                status_code=400,
                detail="The reference image is empty."
            )

    try:
        result = analyze_product_image(
            image_bytes,
            mime_type=file.content_type,
            reference_image_bytes=reference_bytes,
            reference_mime_type=reference_file.content_type if reference_file else None
        )

        return {
            "status": "success",
            "message": "Product scan completed",
            "result": result
        }

    except Exception as error:
        print("Product scan error:", repr(error))

        raise HTTPException(
            status_code=502,
            detail="Product scanning failed. Please try again."
        )

