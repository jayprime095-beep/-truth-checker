
import sqlite3
import secrets
import string
import hashlib
import hmac
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from pathlib import Path
from datetime import datetime, timedelta, timezone
def hash_admin_otp(code):
    """Hash an administrator OTP using the private server secret."""

    import os

    secret = os.getenv("TRUTH_CHECKER_OTP_SECRET")

    if not secret:
        raise RuntimeError("OTP security secret is not configured.")

    return hmac.new(
        secret.encode("utf-8"),
        code.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

# Keep the database in the backend folder.
DATABASE_PATH = Path(__file__).resolve().parent / "truth_checker.db"

# 32-character alphabet without confusing characters such as 0, O, 1 and I.
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 20
MAX_BATCH_QUANTITY = 10000


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    """Create or safely upgrade the central product registry."""

    connection = get_connection()

    try:
        
                # Registered companies and their business details.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS companies (
                id TEXT PRIMARY KEY,
                business_name TEXT NOT NULL,
                business_type TEXT,
                cac_number TEXT,
                business_address TEXT,
                country TEXT,
                state TEXT,
                business_phone TEXT,
                business_email TEXT NOT NULL,
                owner_name TEXT,
                owner_email TEXT,
                status TEXT DEFAULT 'PENDING',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Individual administrator accounts for registered companies.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS company_admins (
                id TEXT PRIMARY KEY,
                company_id TEXT NOT NULL,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                pin_hash TEXT,
                failed_pin_attempts INTEGER DEFAULT 0,
pin_locked_until TEXT,
                email_verified INTEGER DEFAULT 0,
                status TEXT DEFAULT 'PENDING',
                failed_login_attempts INTEGER DEFAULT 0,
                locked_until TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (company_id) REFERENCES companies(id)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_company_admins_company
            ON company_admins(company_id)
        """)
                # Safely upgrade existing company administrator accounts.
        admin_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(company_admins)"
            ).fetchall()
        }

        if "failed_pin_attempts" not in admin_columns:
            connection.execute("""
                ALTER TABLE company_admins
                ADD COLUMN failed_pin_attempts INTEGER DEFAULT 0
            """)

        if "pin_locked_until" not in admin_columns:
            connection.execute("""
                ALTER TABLE company_admins
                ADD COLUMN pin_locked_until TEXT
            """)
        # Secure email OTP verification records for company administrators.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS admin_email_otps (
                id TEXT PRIMARY KEY,
                admin_id TEXT NOT NULL,
                code_hash TEXT NOT NULL,
                purpose TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                attempts INTEGER DEFAULT 0,
                used_at TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (admin_id)
                    REFERENCES company_admins(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_admin_email_otps_admin
            ON admin_email_otps(admin_id, purpose)
        """)
        # Product identities submitted by registered companies.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS product_catalogue (
                id TEXT PRIMARY KEY,
                company_id TEXT NOT NULL,
                product_name TEXT NOT NULL,
                brand_name TEXT,
                category TEXT,
                subcategory TEXT,
                description TEXT,
                image TEXT,
                manufacturing_location TEXT,
                nafdac_number TEXT,
                status TEXT DEFAULT 'PENDING',
                review_note TEXT,
                reviewed_at TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (company_id) REFERENCES companies(id)
            )
        """)

        # Independent review history for registered products.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS product_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id TEXT NOT NULL,
                reviewer_id TEXT,
                decision TEXT NOT NULL,
                review_note TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (product_id) REFERENCES product_catalogue(id)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_catalogue_company
            ON product_catalogue(company_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_catalogue_status
            ON product_catalogue(status)
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                brand TEXT,
                product_type TEXT DEFAULT 'UNKNOWN',
                approval TEXT DEFAULT 'PENDING',
                expiry TEXT,
                batch TEXT,
                manufacturer TEXT,
                reg_number TEXT,
                production TEXT,
                image TEXT,
                business TEXT,
                safety TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                reviewed_at TEXT,
                review_note TEXT
            )
        """)

        # Safely add columns to existing databases.
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(products)"
            ).fetchall()
        }

        if "reviewed_at" not in columns:
            connection.execute(
                "ALTER TABLE products ADD COLUMN reviewed_at TEXT"
            )

        if "review_note" not in columns:
            connection.execute(
                "ALTER TABLE products ADD COLUMN review_note TEXT"
            )

        if "batch_id" not in columns:
            connection.execute(
                "ALTER TABLE products ADD COLUMN batch_id TEXT"
            )

        # Shared information for a production batch.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS production_batches (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                brand TEXT,
                batch TEXT,
                quantity INTEGER NOT NULL,
                manufacturer TEXT,
                reg_number TEXT,
                production TEXT,
                expiry TEXT,
                image TEXT,
                business TEXT,
                safety TEXT,
                status TEXT DEFAULT 'PENDING',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                reviewed_at TEXT,
                review_note TEXT
            )
        """)

                # Link new production batches to their approved catalogue product.
        batch_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(production_batches)"
            ).fetchall()
        }

        if "catalogue_product_id" not in batch_columns:
            connection.execute(
                "ALTER TABLE production_batches ADD COLUMN catalogue_product_id TEXT"
            )

        # Link every generated unit code to its catalogue product.
        product_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(products)"
            ).fetchall()
        }

        if "catalogue_product_id" not in product_columns:
            connection.execute(
                "ALTER TABLE products ADD COLUMN catalogue_product_id TEXT"
            )

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_batches_catalogue_product
            ON production_batches(catalogue_product_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_products_catalogue_product
            ON products(catalogue_product_id)
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_products_code
            ON products(code)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_products_batch_id
            ON products(batch_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_batches_status
            ON production_batches(status)
        """)
        # Security audit trail for company administrator actions.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS security_audit_logs (
                id TEXT PRIMARY KEY,
                admin_id TEXT,
                company_id TEXT,
                action TEXT NOT NULL,
                outcome TEXT NOT NULL,
                details TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (admin_id)
                    REFERENCES company_admins(id),
                FOREIGN KEY (company_id)
                    REFERENCES companies(id)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_security_audit_admin
            ON security_audit_logs(admin_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_security_audit_created
            ON security_audit_logs(created_at)
        """)
        connection.commit()

    finally:
        connection.close()

def log_security_event(
    admin_id,
    company_id,
    action,
    outcome,
    details=None
):
    """Record a company administrator security event."""

    allowed_outcomes = {
        "SUCCESS",
        "FAILED",
        "BLOCKED"
    }

    if outcome not in allowed_outcomes:
        raise ValueError("Invalid security audit outcome.")

    if not action or not action.strip():
        raise ValueError("Security audit action is required.")

    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO security_audit_logs (
                id,
                admin_id,
                company_id,
                action,
                outcome,
                details
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            secrets.token_urlsafe(18),
            admin_id,
            company_id,
            action.strip(),
            outcome,
            details[:1000] if details else None
        ))

        connection.commit()

        return True

    finally:
        connection.close()
def add_product(product_data):
    """Save a manually submitted individual product as PENDING."""

    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO products (
                code, name, brand, product_type, approval,
                expiry, batch, manufacturer, reg_number,
                production, image, business, safety
            )
            VALUES (?, ?, ?, ?, 'PENDING', ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            product_data["code"].strip(),
            product_data["name"].strip(),
            product_data.get("brand"),
            "UNKNOWN",
            product_data.get("expiry"),
            product_data.get("batch"),
            product_data.get("manufacturer"),
            product_data.get("reg_number"),
            product_data.get("production"),
            product_data.get("image"),
            product_data.get("business"),
            product_data.get("safety")
        ))

        connection.commit()
        return get_product_by_code(product_data["code"])

    finally:
        connection.close()


def generate_product_code():
    """Generate an unpredictable individual product code."""

    random_part = "".join(
        secrets.choice(CODE_ALPHABET)
        for _ in range(CODE_LENGTH)
    )

    return "TC-" + random_part


def create_production_batch(batch_data, company_id):
    """
    Create a production batch using an approved catalogue product
    belonging to the authenticated company.

    The batch and all generated product codes are saved together.
    """

    catalogue_product_id = str(
        batch_data.get("catalogue_product_id") or ""
    ).strip()

    if not catalogue_product_id:
        raise ValueError("Please select an approved catalogue product.")

    batch_number = str(batch_data.get("batch") or "").strip()

    if not batch_number:
        raise ValueError("Production batch number is required.")

    production = str(batch_data.get("production") or "").strip()
    expiry = str(batch_data.get("expiry") or "").strip()

    if not production:
        raise ValueError("Production date is required.")

    if not expiry:
        raise ValueError("Expiry date is required.")

    try:
        quantity = int(batch_data.get("quantity"))
    except (TypeError, ValueError):
        raise ValueError("Quantity must be a whole number.")

    if quantity < 1 or quantity > MAX_BATCH_QUANTITY:
        raise ValueError(
            f"Quantity must be between 1 and {MAX_BATCH_QUANTITY}."
        )

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        # Confirm that the product belongs to this company
        # and that both the product and company are approved.
        catalogue = connection.execute("""
            SELECT
                p.*,
                c.business_name,
                c.cac_number,
                c.status AS company_status
            FROM product_catalogue p
            JOIN companies c ON c.id = p.company_id
            WHERE p.id = ?
              AND p.company_id = ?
        """, (catalogue_product_id, company_id)).fetchone()

        if not catalogue:
            raise ValueError(
                "The selected catalogue product does not belong "
                "to your company."
            )

        if catalogue["company_status"] != "APPROVED":
            raise ValueError(
                "Your company must be approved before creating batches."
            )

        if catalogue["status"] != "APPROVED":
            raise ValueError(
                "This catalogue product has not been approved by "
                "Truth Checker."
            )

        # Product identity comes from the approved catalogue,
        # not from information submitted by the browser.
        metadata = {
            "name": catalogue["product_name"],
            "brand": catalogue["brand_name"],
            "product_type": catalogue["category"] or "UNKNOWN",
            "batch": batch_number,
            "manufacturer": catalogue["business_name"],
            "reg_number": (
                catalogue["nafdac_number"]
                or catalogue["cac_number"]
            ),
            "production": production,
            "expiry": expiry,
            "image": catalogue["image"],
            "business": catalogue["business_name"],
            "safety": None
        }

        batch_id = secrets.token_urlsafe(18)

        connection.execute("""
            INSERT INTO production_batches (
                id,
                name,
                brand,
                batch,
                quantity,
                manufacturer,
                reg_number,
                production,
                expiry,
                image,
                business,
                safety,
                status,
                catalogue_product_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
        """, (
            batch_id,
            metadata["name"],
            metadata["brand"],
            metadata["batch"],
            quantity,
            metadata["manufacturer"],
            metadata["reg_number"],
            metadata["production"],
            metadata["expiry"],
            metadata["image"],
            metadata["business"],
            metadata["safety"],
            catalogue_product_id
        ))

        # Load existing codes and reserve each new code.
        existing_codes = {
            row["code"].upper()
            for row in connection.execute(
                "SELECT code FROM products"
            ).fetchall()
        }

        generated_codes = []
        reserved_codes = set(existing_codes)

        for _ in range(quantity):
            for attempt in range(100):
                code = generate_product_code()

                if code.upper() not in reserved_codes:
                    reserved_codes.add(code.upper())
                    generated_codes.append(code)
                    break
            else:
                raise RuntimeError(
                    "Could not generate a unique product code. "
                    "Please retry."
                )

        product_rows = [
            (
                code,
                metadata["name"],
                metadata["brand"],
                metadata["product_type"],
                "PENDING",
                metadata["expiry"],
                metadata["batch"],
                metadata["manufacturer"],
                metadata["reg_number"],
                metadata["production"],
                metadata["image"],
                metadata["business"],
                metadata["safety"],
                batch_id,
                catalogue_product_id
            )
            for code in generated_codes
        ]

        connection.executemany("""
            INSERT INTO products (
                code,
                name,
                brand,
                product_type,
                approval,
                expiry,
                batch,
                manufacturer,
                reg_number,
                production,
                image,
                business,
                safety,
                batch_id,
                catalogue_product_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, product_rows)

        connection.commit()

        return {
            "batch_id": batch_id,
            "catalogue_product_id": catalogue_product_id,
            "quantity": quantity,
            "status": "PENDING",
            "generated_codes": generated_codes
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_batch_by_id(batch_id):
    """Find a production batch by its internal ID."""

    connection = get_connection()

    try:
        batch = connection.execute("""
            SELECT *
            FROM production_batches
            WHERE id = ?
        """, (batch_id,)).fetchone()

        return dict(batch) if batch else None

    finally:
        connection.close()


def get_production_batches():
    """Get all production batches, newest first."""

    connection = get_connection()

    try:
        batches = connection.execute("""
            SELECT *
            FROM production_batches
            ORDER BY created_at DESC
        """).fetchall()

        return [dict(batch) for batch in batches]

    finally:
        connection.close()


def get_pending_batches():
    """Get batches waiting for administrator review."""

    connection = get_connection()

    try:
        batches = connection.execute("""
            SELECT *
            FROM production_batches
            WHERE status = 'PENDING'
            ORDER BY created_at DESC
        """).fetchall()

        return [dict(batch) for batch in batches]

    finally:
        connection.close()


def review_batch(batch_id, approval, review_note=None):
    """Approve or reject an entire batch and all its product units."""

    approval = approval.strip().upper()

    if approval not in ("APPROVED", "REJECTED"):
        raise ValueError("Approval must be APPROVED or REJECTED.")

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        cursor = connection.execute("""
            UPDATE production_batches
            SET status = ?,
                review_note = ?,
                reviewed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
              AND status = 'PENDING'
        """, (approval, review_note, batch_id))

        if cursor.rowcount == 0:
            connection.rollback()
            return None

        connection.execute("""
            UPDATE products
            SET approval = ?,
                review_note = ?,
                reviewed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE batch_id = ?
              AND approval = 'PENDING'
        """, (approval, review_note, batch_id))

        connection.commit()
        return get_batch_by_id(batch_id)

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_product_by_code(code):
    """Find an individual product using its unique code."""

    connection = get_connection()

    try:
        product = connection.execute("""
            SELECT *
            FROM products
            WHERE LOWER(code) = LOWER(?)
        """, (code.strip(),)).fetchone()

        return dict(product) if product else None

    finally:
        connection.close()


def get_pending_products():
    """Get individual products waiting for administrator review."""

    connection = get_connection()

    try:
        products = connection.execute("""
            SELECT *
            FROM products
            WHERE approval = 'PENDING'
            ORDER BY created_at DESC
        """).fetchall()

        return [dict(product) for product in products]

    finally:
        connection.close()


def review_product(code, approval, review_note=None):
    """Approve or reject an individually submitted product."""

    approval = approval.strip().upper()

    if approval not in ("APPROVED", "REJECTED"):
        raise ValueError("Approval must be APPROVED or REJECTED.")

    connection = get_connection()

    try:
        cursor = connection.execute("""
            UPDATE products
            SET approval = ?,
                review_note = ?,
                reviewed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE LOWER(code) = LOWER(?)
              AND approval = 'PENDING'
              AND batch_id IS NULL
        """, (approval, review_note, code.strip()))

        connection.commit()

        if cursor.rowcount == 0:
            return None

        return get_product_by_code(code)

    finally:
        connection.close()


def register_company(company_data):
    """Register a new company for independent review."""

    company_id = secrets.token_urlsafe(18)

    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO companies (
                id, business_name, business_type, cac_number,
                business_address, country, state, business_phone,
                business_email, owner_name, owner_email, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING')
        """, (
            company_id,
            company_data["business_name"],
            company_data.get("business_type"),
            company_data.get("cac_number"),
            company_data.get("business_address"),
            company_data.get("country"),
            company_data.get("state"),
            company_data.get("business_phone"),
            company_data["business_email"],
            company_data.get("owner_name"),
            company_data.get("owner_email")
        ))

        connection.commit()

        return get_company_by_id(company_id)

    finally:
        connection.close()


def get_company_by_id(company_id):
    """Retrieve a company using its internal ID."""

    connection = get_connection()

    try:
        company = connection.execute("""
            SELECT *
            FROM companies
            WHERE id = ?
        """, (company_id,)).fetchone()

        return dict(company) if company else None

    finally:
        connection.close()


def get_pending_companies():
    """Retrieve companies awaiting independent review."""

    connection = get_connection()

    try:
        companies = connection.execute("""
            SELECT *
            FROM companies
            WHERE status = 'PENDING'
            ORDER BY created_at DESC
        """).fetchall()

        return [dict(company) for company in companies]

    finally:
        connection.close()


def review_company(company_id, decision):
    """Approve or reject a company application."""

    decision = decision.strip().upper()

    if decision not in ("APPROVED", "REJECTED"):
        raise ValueError("Decision must be APPROVED or REJECTED.")

    connection = get_connection()

    try:
        cursor = connection.execute("""
            UPDATE companies
            SET status = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
              AND status = 'PENDING'
        """, (decision, company_id))

        connection.commit()

        if cursor.rowcount == 0:
            return None

        return get_company_by_id(company_id)

    finally:
        connection.close()
def submit_catalogue_product(company_id, product_data):
    """Submit a product identity under an approved company."""

    connection = get_connection()

    try:
        company = connection.execute("""
            SELECT id, status
            FROM companies
            WHERE id = ?
        """, (company_id,)).fetchone()

        if not company:
            raise ValueError("Company not found.")

        if company["status"] != "APPROVED":
            raise ValueError(
                "Only approved companies can submit products."
            )

        product_id = secrets.token_urlsafe(18)

        connection.execute("""
            INSERT INTO product_catalogue (
                id, company_id, product_name, brand_name,
                category, subcategory, description, image,
                manufacturing_location, nafdac_number, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING')
        """, (
            product_id,
            company_id,
            product_data["product_name"],
            product_data.get("brand_name"),
            product_data.get("category"),
            product_data.get("subcategory"),
            product_data.get("description"),
            product_data.get("image"),
            product_data.get("manufacturing_location"),
            product_data.get("nafdac_number")
        ))

        connection.commit()

        return get_catalogue_product_by_id(product_id)

    finally:
        connection.close()


def get_catalogue_product_by_id(product_id):
    """Retrieve a catalogue product by its internal ID."""

    connection = get_connection()

    try:
        product = connection.execute("""
            SELECT p.*, c.business_name
            FROM product_catalogue p
            JOIN companies c ON c.id = p.company_id
            WHERE p.id = ?
        """, (product_id,)).fetchone()

        return dict(product) if product else None

    finally:
        connection.close()


def get_pending_catalogue_products():
    """Retrieve product identities awaiting independent review."""

    connection = get_connection()

    try:
        products = connection.execute("""
            SELECT p.*, c.business_name
            FROM product_catalogue p
            JOIN companies c ON c.id = p.company_id
            WHERE p.status = 'PENDING'
            ORDER BY p.created_at DESC
        """).fetchall()

        return [dict(product) for product in products]

    finally:
        connection.close()


def get_company_catalogue(company_id):
    """Retrieve catalogue products belonging to one company."""

    connection = get_connection()

    try:
        products = connection.execute("""
            SELECT *
            FROM product_catalogue
            WHERE company_id = ?
            ORDER BY created_at DESC
        """, (company_id,)).fetchall()

        return [dict(product) for product in products]

    finally:
        connection.close()


def get_approved_catalogue_products(company_id):
    """Retrieve approved products belonging to one company."""

    connection = get_connection()

    try:
        products = connection.execute("""
            SELECT *
            FROM product_catalogue
            WHERE company_id = ?
              AND status = 'APPROVED'
            ORDER BY created_at DESC
        """, (company_id,)).fetchall()

        return [dict(product) for product in products]

    finally:
        connection.close()


def review_catalogue_product(
    product_id,
    decision,
    reviewer_id=None,
    review_note=None
):
    """Record an independent product identity review."""

    decision = decision.strip().upper()

    if decision not in ("APPROVED", "REJECTED"):
        raise ValueError(
            "Decision must be APPROVED or REJECTED."
        )

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        cursor = connection.execute("""
            UPDATE product_catalogue
            SET status = ?,
                review_note = ?,
                reviewed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
              AND status = 'PENDING'
        """, (decision, review_note, product_id))

        if cursor.rowcount == 0:
            connection.rollback()
            return None

        connection.execute("""
            INSERT INTO product_reviews (
                product_id, reviewer_id, decision, review_note
            )
            VALUES (?, ?, ?, ?)
        """, (
            product_id,
            reviewer_id,
            decision,
            review_note
        ))

        connection.commit()

        return get_catalogue_product_by_id(product_id)

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
def register_company_admin(company_id, full_name, email, password_hash):
    """Register an administrator under an approved company."""

    connection = get_connection()

    try:
        company = connection.execute("""
            SELECT id, status
            FROM companies
            WHERE id = ?
        """, (company_id,)).fetchone()

        if not company:
            raise ValueError("Company not found.")

        if company["status"] != "APPROVED":
            raise ValueError(
                "Only approved companies can register administrators."
            )

        admin_id = secrets.token_urlsafe(18)

        connection.execute("""
            INSERT INTO company_admins (
                id,
                company_id,
                full_name,
                email,
                password_hash,
                email_verified,
                status
            )
            VALUES (?, ?, ?, ?, ?, 0, 'PENDING')
        """, (
            admin_id,
            company_id,
            full_name.strip(),
            email.strip().lower(),
            password_hash
        ))

        connection.commit()

        return {
            "id": admin_id,
            "company_id": company_id,
            "full_name": full_name.strip(),
            "email": email.strip().lower(),
            "email_verified": False,
            "status": "PENDING"
        }

    finally:
        connection.close()

def create_admin_email_otp(admin_id, purpose="EMAIL_VERIFICATION"):
    """Generate a secure, rate-limited administrator OTP."""

    allowed_purposes = {
        "EMAIL_VERIFICATION",
        "SENSITIVE_ACTION"
    }

    if purpose not in allowed_purposes:
        raise ValueError("Invalid OTP purpose.")

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        admin = connection.execute("""
            SELECT
                a.id,
                a.status,
                a.email_verified,
                c.status AS company_status
            FROM company_admins a
            JOIN companies c ON c.id = a.company_id
            WHERE a.id = ?
        """, (admin_id,)).fetchone()

        if not admin:
            raise ValueError("Administrator account not found.")

        if admin["company_status"] != "APPROVED":
            raise ValueError("Company account is not approved.")

        if purpose == "SENSITIVE_ACTION":
            if (
                admin["status"] != "ACTIVE"
                or not admin["email_verified"]
            ):
                raise ValueError(
                    "Administrator account is not active and verified."
                )

        elif admin["status"] != "PENDING":
            raise ValueError(
                "Email verification is not available for this account."
            )

        # Allow a maximum of three requests per 15 minutes.
        recent_requests = connection.execute("""
            SELECT COUNT(*) AS total
            FROM admin_email_otps
            WHERE admin_id = ?
              AND purpose = ?
              AND created_at >= datetime('now', '-15 minutes')
        """, (admin_id, purpose)).fetchone()["total"]

        if recent_requests >= 3:
            raise ValueError(
                "OTP request limit reached. Please try again later."
            )

        now = datetime.now(timezone.utc)
        now_text = now.isoformat()

        # Invalidate any previous unused OTP for this purpose.
        connection.execute("""
            UPDATE admin_email_otps
            SET used_at = ?
            WHERE admin_id = ?
              AND purpose = ?
              AND used_at IS NULL
        """, (now_text, admin_id, purpose))

        code = f"{secrets.randbelow(1000000):06d}"
        code_hash = hash_admin_otp(code)
        expires_at = (
            now + timedelta(minutes=10)
        ).isoformat()

        otp_id = secrets.token_urlsafe(18)

        connection.execute("""
            INSERT INTO admin_email_otps (
                id, admin_id, code_hash, purpose, expires_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            otp_id,
            admin_id,
            code_hash,
            purpose,
            expires_at
        ))

        connection.commit()

        return code

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

    """Generate and store a secure six-digit administrator OTP."""

    code = f"{secrets.randbelow(1000000):06d}"
    code_hash = hash_admin_otp(code)

    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(minutes=10)).isoformat()

    connection = get_connection()

    try:
        admin = connection.execute("""
            SELECT id, status
            FROM company_admins
            WHERE id = ?
        """, (admin_id,)).fetchone()

        if not admin:
            raise ValueError("Administrator account not found.")

        connection.execute("""
            UPDATE admin_email_otps
            SET used_at = ?
            WHERE admin_id = ?
              AND purpose = ?
              AND used_at IS NULL
        """, (now.isoformat(), admin_id, purpose))

        otp_id = secrets.token_urlsafe(18)

        connection.execute("""
            INSERT INTO admin_email_otps (
                id, admin_id, code_hash, purpose, expires_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (otp_id, admin_id, code_hash, purpose, expires_at))

        connection.commit()

        return code

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

def invalidate_admin_email_otp(admin_id, purpose="SENSITIVE_ACTION"):
    """Invalidate the latest unused administrator OTP."""

    allowed_purposes = {
        "EMAIL_VERIFICATION",
        "SENSITIVE_ACTION"
    }

    if purpose not in allowed_purposes:
        raise ValueError("Invalid OTP purpose.")

    connection = get_connection()

    try:
        now_text = datetime.now(timezone.utc).isoformat()

        connection.execute("""
            UPDATE admin_email_otps
            SET used_at = ?
            WHERE id = (
                SELECT id
                FROM admin_email_otps
                WHERE admin_id = ?
                  AND purpose = ?
                  AND used_at IS NULL
                ORDER BY created_at DESC
                LIMIT 1
            )
        """, (now_text, admin_id, purpose))

        connection.commit()
        return True

    finally:
        connection.close()
def verify_admin_email_otp(admin_id, submitted_code, purpose="EMAIL_VERIFICATION"):
    """Verify an administrator OTP securely."""

    allowed_purposes = {
        "EMAIL_VERIFICATION",
        "SENSITIVE_ACTION"
    }

    if purpose not in allowed_purposes:
        raise ValueError("Invalid OTP purpose.")

    submitted_code = str(submitted_code)

    if len(submitted_code) != 6 or not submitted_code.isdigit():
        return False

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        now = datetime.now(timezone.utc)
        now_text = now.isoformat()

        otp = connection.execute("""
            SELECT *
            FROM admin_email_otps
            WHERE admin_id = ?
              AND purpose = ?
              AND used_at IS NULL
            ORDER BY created_at DESC
            LIMIT 1
        """, (admin_id, purpose)).fetchone()

        if not otp:
            connection.rollback()
            return False

        if datetime.fromisoformat(otp["expires_at"]) <= now:
            connection.execute("""
                UPDATE admin_email_otps
                SET used_at = ?
                WHERE id = ?
            """, (now_text, otp["id"]))
            connection.commit()
            return False

        if otp["attempts"] >= 5:
            connection.execute("""
                UPDATE admin_email_otps
                SET used_at = ?
                WHERE id = ?
            """, (now_text, otp["id"]))
            connection.commit()
            return False

        admin = connection.execute("""
            SELECT a.id, a.status, c.status AS company_status
            FROM company_admins a
            JOIN companies c ON c.id = a.company_id
            WHERE a.id = ?
        """, (admin_id,)).fetchone()

        if not admin or admin["company_status"] != "APPROVED":
            connection.execute("""
                UPDATE admin_email_otps
                SET used_at = ?
                WHERE id = ?
            """, (now_text, otp["id"]))
            connection.commit()
            return False

        submitted_hash = hash_admin_otp(submitted_code)

        if not hmac.compare_digest(submitted_hash, otp["code_hash"]):
            connection.execute("""
                UPDATE admin_email_otps
                SET attempts = attempts + 1
                WHERE id = ?
            """, (otp["id"],))
            connection.commit()
            return False

        connection.execute("""
            UPDATE admin_email_otps
            SET used_at = ?
            WHERE id = ?
        """, (now_text, otp["id"]))

        if purpose == "EMAIL_VERIFICATION":
            connection.execute("""
                UPDATE company_admins
                SET email_verified = 1,
                    status = 'ACTIVE',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                  AND status = 'PENDING'
            """, (admin_id,))

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()



def get_company_admin_by_email(email):
    """Find a company administrator and their company's approval status."""

    connection = get_connection()

    try:
        admin = connection.execute("""
            SELECT
                a.id,
                a.company_id,
                a.full_name,
                a.email,
                a.password_hash,
                a.email_verified,
                a.status,
                a.failed_login_attempts,
                a.locked_until,
                c.status AS company_status
            FROM company_admins a
            JOIN companies c ON c.id = a.company_id
            WHERE a.email = ?
        """, (email.strip().lower(),)).fetchone()

        return dict(admin) if admin else None

    finally:
        connection.close()




def get_company_admin_by_id(admin_id):
    """Retrieve administrator details without exposing password or PIN hashes."""

    connection = get_connection()

    try:
        admin = connection.execute("""
            SELECT
                a.id,
                a.company_id,
                a.full_name,
                a.email,
                a.email_verified,
                a.status,
                CASE
                    WHEN a.pin_hash IS NULL THEN 0
                    ELSE 1
                END AS pin_configured,
                c.status AS company_status
            FROM company_admins a
            JOIN companies c ON c.id = a.company_id
            WHERE a.id = ?
        """, (admin_id,)).fetchone()

        return dict(admin) if admin else None

    finally:
        connection.close()



def record_company_admin_failed_login(admin_id, max_attempts=5):
    """Record a failed login and temporarily lock the account."""

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        admin = connection.execute("""
            SELECT failed_login_attempts
            FROM company_admins
            WHERE id = ?
        """, (admin_id,)).fetchone()

        if not admin:
            connection.rollback()
            return

        attempts = admin["failed_login_attempts"] + 1

        if attempts >= max_attempts:
            locked_until = (
                datetime.now(timezone.utc) + timedelta(minutes=15)
            ).isoformat()

            connection.execute("""
                UPDATE company_admins
                SET failed_login_attempts = 0,
                    locked_until = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (locked_until, admin_id))
        else:
            connection.execute("""
                UPDATE company_admins
                SET failed_login_attempts = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (attempts, admin_id))

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def reset_company_admin_failed_login(admin_id):
    """Reset failed login tracking after successful authentication."""

    connection = get_connection()

    try:
        connection.execute("""
            UPDATE company_admins
            SET failed_login_attempts = 0,
                locked_until = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (admin_id,))

        connection.commit()

    finally:
        connection.close()


def set_company_admin_pin(admin_id, pin):
    """Set an administrator's initial six-digit security PIN."""

    pin = str(pin)

    if len(pin) != 6 or not pin.isdigit():
        raise ValueError("PIN must contain exactly six digits.")

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        admin = connection.execute("""
            SELECT a.id, a.pin_hash, a.status, a.email_verified,
                   c.status AS company_status
            FROM company_admins a
            JOIN companies c ON c.id = a.company_id
            WHERE a.id = ?
        """, (admin_id,)).fetchone()

        if not admin:
            raise ValueError("Administrator account not found.")

        if (
            admin["status"] != "ACTIVE"
            or not admin["email_verified"]
            or admin["company_status"] != "APPROVED"
        ):
            raise ValueError("Administrator account is not active.")

        if admin["pin_hash"]:
            raise ValueError("A PIN is already configured.")

        pin_hash = PasswordHasher().hash(pin)

        connection.execute("""
            UPDATE company_admins
            SET pin_hash = ?,
                failed_pin_attempts = 0,
                pin_locked_until = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (pin_hash, admin_id))

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()



def verify_company_admin_pin(admin_id, submitted_pin):
    """Verify a PIN and lock the account after five incorrect attempts."""

    submitted_pin = str(submitted_pin)

    if len(submitted_pin) != 6 or not submitted_pin.isdigit():
        return False

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        admin = connection.execute("""
            SELECT a.id, a.pin_hash, a.status, a.email_verified,
                   a.failed_pin_attempts, a.pin_locked_until,
                   c.status AS company_status
            FROM company_admins a
            JOIN companies c ON c.id = a.company_id
            WHERE a.id = ?
        """, (admin_id,)).fetchone()

        if (
            not admin
            or admin["status"] != "ACTIVE"
            or not admin["email_verified"]
            or admin["company_status"] != "APPROVED"
            or not admin["pin_hash"]
        ):
            connection.rollback()
            return False

        now = datetime.now(timezone.utc)

        if admin["pin_locked_until"]:
            locked_until = datetime.fromisoformat(
                admin["pin_locked_until"]
            )

            if locked_until.tzinfo is None:
                locked_until = locked_until.replace(
                    tzinfo=timezone.utc
                )

            if locked_until > now:
                connection.rollback()
                return "LOCKED"

        pin_is_valid = False

        try:
            pin_is_valid = PasswordHasher().verify(
                admin["pin_hash"],
                submitted_pin
            )
        except (VerifyMismatchError, InvalidHashError):
            pin_is_valid = False

        if pin_is_valid:
            connection.execute("""
                UPDATE company_admins
                SET failed_pin_attempts = 0,
                    pin_locked_until = NULL,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (admin_id,))

            connection.commit()
            return True

        attempts = (admin["failed_pin_attempts"] or 0) + 1

        if attempts >= 5:
            locked_until = (
                now + timedelta(minutes=15)
            ).isoformat()

            connection.execute("""
                UPDATE company_admins
                SET failed_pin_attempts = 0,
                    pin_locked_until = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (locked_until, admin_id))

            connection.commit()
            return "LOCKED"

        connection.execute("""
            UPDATE company_admins
            SET failed_pin_attempts = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (attempts, admin_id))

        connection.commit()
        return False

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()



def reset_company_admin_pin_attempts(admin_id):
    """Clear PIN lockout tracking."""

    connection = get_connection()

    try:
        connection.execute("""
            UPDATE company_admins
            SET failed_pin_attempts = 0,
                pin_locked_until = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (admin_id,))

        connection.commit()

    finally:
        connection.close()

# Initialize and upgrade the database when this module loads.
initialize_database()
