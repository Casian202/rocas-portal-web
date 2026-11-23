"""
Two-Factor Authentication Service for ITSM Portal

This module provides 2FA functionality for admin login.
"""

import secrets
import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


def generate_2fa_code() -> str:
    """Generate a 6-digit 2FA code"""
    return ''.join([str(secrets.randbelow(10)) for _ in range(6)])


def generate_session_token() -> str:
    """Generate a secure session token for 2FA flow"""
    return secrets.token_urlsafe(32)


async def send_2fa_code_email(email: str, code: str, username: str) -> bool:
    """
    Send 2FA code via email

    Args:
        email: Recipient email address
        code: 6-digit verification code
        username: Username for personalization

    Returns:
        True if email sent successfully, False otherwise
    """
    try:
        from services.email_service import send_email_async
    except ImportError:
        # Fallback for direct imports
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
        from services.email_service import send_email_async

    subject = f"Cod de verificare pentru {username}"
    body = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
</head>
<body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
    <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 20px; border-radius: 10px 10px 0 0;">
        <h1 style="color: white; margin: 0;">Cod de verificare 2FA</h1>
    </div>
    <div style="background: #f9f9f9; padding: 20px; border-radius: 0 0 10px 10px;">
        <p style="font-size: 16px;">Salut <strong>{username}</strong>,</p>
        <p style="font-size: 16px;">Ati solicitat autentificarea cu cod de verificare.</p>
        <div style="background: white; padding: 20px; border-radius: 8px; text-align: center; margin: 20px 0;">
            <p style="font-size: 14px; color: #666;">Codul dvs. de verificare:</p>
            <p style="font-size: 36px; font-weight: bold; letter-spacing: 8px; color: #667eea;">{code}</p>
        </div>
        <p style="font-size: 14px; color: #666;">Acest cod este valabil <strong>10 minute</strong>.</p>
        <p style="font-size: 14px; color: #666;">Daca nu ati solicitat acest cod, ignorati acest email.</p>
        <hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
        <p style="font-size: 12px; color: #999;">ITSM Portal - Sistem de gestionare a tichetelor</p>
    </div>
</body>
</html>
"""

    try:
        await send_email_async(
            to_email=email,
            subject=subject,
            body=body,
            html=True
        )
        logger.info(f"2FA email sent to {email}")
        return True
    except Exception as e:
        logger.error(f"Failed to send 2FA email to {email}: {e}")
        return False


async def create_2fa_code(db: AsyncSession, user_email: str, ip_address: str = None) -> tuple:
    """
    Create and store a new 2FA code in the database

    Args:
        db: Database session
        user_email: User email address
        ip_address: Optional IP address of the requester

    Returns:
        Tuple of (code, session_token)
    """
    from models import TwoFactorCode

    # Delete any existing codes for this email
    await db.execute(
        delete(TwoFactorCode).where(TwoFactorCode.user_email == user_email)
    )

    # Generate new code and session token
    code = generate_2fa_code()
    session_token = generate_session_token()

    # Store in database
    two_factor_code = TwoFactorCode(
        user_email=user_email,
        code=code,
        method='email',
        expires_at=datetime.utcnow() + timedelta(minutes=10),
        session_token=session_token,
        ip_address=ip_address
    )
    db.add(two_factor_code)
    await db.commit()

    return code, session_token


async def verify_2fa_code(db: AsyncSession, session_token: str, code: str) -> dict:
    """
    Verify a 2FA code

    Args:
        db: Database session
        session_token: Session token from the request
        code: 6-digit code to verify

    Returns:
        Dict with 'success' and 'message' keys, and 'user_email' if successful

    Raises:
        HTTPException if verification fails
    """
    from models import TwoFactorCode
    from fastapi import HTTPException

    # Find the code
    result = await db.execute(
        select(TwoFactorCode).where(
            TwoFactorCode.session_token == session_token,
            TwoFactorCode.used == False
        )
    )
    stored_code = result.scalar_one_or_none()

    if not stored_code:
        raise HTTPException(status_code=401, detail="Sesiune invalida sau expirata.")

    # Check expiration
    if stored_code.expires_at < datetime.utcnow():
        raise HTTPException(status_code=401, detail="Codul a expirat. Solicitati un nou cod.")

    # Check attempts (max 5)
    if stored_code.attempts >= 5:
        await db.execute(
            delete(TwoFactorCode).where(TwoFactorCode.id == stored_code.id)
        )
        await db.commit()
        raise HTTPException(status_code=429, detail="Prea multe incercari. Solicitati un nou cod.")

    # Verify code
    if stored_code.code != code:
        stored_code.attempts += 1
        await db.commit()
        remaining = 5 - stored_code.attempts
        raise HTTPException(
            status_code=401,
            detail=f"Cod incorect. Mai aveti {remaining} incercari."
        )

    # Mark as used
    stored_code.used = True
    await db.commit()

    return {
        "success": True,
        "user_email": stored_code.user_email
    }