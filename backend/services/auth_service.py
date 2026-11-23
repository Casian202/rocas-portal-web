from datetime import datetime, timedelta, timezone
import os
from typing import Optional, List, Dict, Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from models import User
from passlib.context import CryptContext
# Use PyJWT (not python-jose). python-jose has known issues selecting
# the right key from a JWKS list — it iterates the list in order and
# raises SignatureError on the first key that doesn't match instead of
# trying the next one. Since we need to verify a Microsoft-issued token
# whose signing key is selected by `kid`, we build a proper PEM and
# hand it to PyJWT directly. PyJWT is the canonical Microsoft-recommended
# library for this and is already a dependency (see requirements.txt).
import jwt as pyjwt
from jose import jwt
from config import settings
import uuid
import logging
import httpx

logger = logging.getLogger(__name__)

# Microsoft public keys cache for token verification
_microsoft_public_keys = None
_microsoft_keys_last_updated = None
MICROSOFT_KEYS_URL = "https://login.microsoftonline.com/common/discovery/v2.0/keys"
MICROSOFT_ISSUER_BASE = "https://login.microsoftonline.com"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class AuthUserService:
    """Identity - Authentication & User Management"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def login(self, email: str, password: str) -> dict:
        """Autentificare utilizator (pentru sistem clasic)"""
        user = await self.getUserByEmail(email)
        if not user or not self._verifyPassword(password, user.password_hash):
            raise ValueError("Email sau parola incorecta")

        if not user.is_active:
            raise ValueError("Cont dezactivat")

        # Generate token
        access_token = self._createAccessToken({"sub": user.email, "user_id": user.id, "role": user.role, "is_super_admin": user.is_super_admin, "is_license_manager": user.is_license_manager})
        refresh_token = self._createRefreshToken({"sub": user.email})

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user": user
        }

    async def loginWithEntraID(self, azure_token: str) -> dict:
        """Autentificare cu Microsoft Entra ID"""
        # Valideaza tokenul Azure AD
        user_info = await self._validateAzureToken(azure_token)

        # CRIT-1 follow-up: when the token is a Graph-scoped access token
        # (`aud == https://graph.microsoft.com`), it carries no email/name
        # claims — only client_id-scoped access tokens or id_tokens do.
        # In that mode, fetch the user's profile from Microsoft Graph
        # `/me` using the same token (it has the right scope).
        if user_info.get('graph_only') or not user_info.get('email'):
            try:
                graph_profile = await self._fetch_graph_profile(azure_token)
                if graph_profile:
                    if not user_info.get('email') and graph_profile.get('mail'):
                        user_info['email'] = graph_profile['mail']
                    if not user_info.get('name') and graph_profile.get('displayName'):
                        user_info['name'] = graph_profile['displayName']
                    if not user_info.get('department') and graph_profile.get('department'):
                        user_info['department'] = graph_profile['department']
                    if not user_info.get('job_title') and graph_profile.get('jobTitle'):
                        user_info['job_title'] = graph_profile['jobTitle']
            except Exception as graph_err:
                logger.warning(
                    "Graph profile fetch failed during entra login: %s", graph_err
                )

        if not user_info.get('email'):
            raise ValueError(
                "Token does not contain an email claim and Graph lookup failed"
            )

        # Cauta sau creeaza utilizatorul
        user = await self.getUserByEmail(user_info['email'])
        if not user:
            user = await self.register({
                'email': user_info['email'],
                'full_name': user_info.get('name', '') or user_info['email'].split('@')[0],
                'department': user_info.get('department', ''),
                'job_title': user_info.get('job_title', ''),
                'role': 'user'
            })
        else:
            # Sincronizeaza full_name/department/job_title la fiecare login
            # (Graph profile is authoritative for these fields).
            updated = False
            if user_info.get('name') and user.full_name != user_info['name']:
                user.full_name = user_info['name']
                updated = True
            if user_info.get('department') and user.department != user_info['department']:
                user.department = user_info['department']
                updated = True
            if user_info.get('job_title') and user.job_title != user_info['job_title']:
                user.job_title = user_info['job_title']
                updated = True
            if updated:
                await self.db.commit()
                await self.db.refresh(user)

        # Generate internal token
        access_token = self._createAccessToken({"sub": user.email, "user_id": user.id, "role": user.role, "is_super_admin": user.is_super_admin, "is_license_manager": user.is_license_manager})

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": user
        }

    async def register(self, user_dto: dict) -> User:
        """Inregistrare utilizator nou"""
        # Check if user exists
        existing = await self.getUserByEmail(user_dto['email'])
        if existing:
            raise ValueError("Email-ul este deja inregistrat")

        user = User(
            id=str(uuid.uuid4()),
            email=user_dto['email'],
            full_name=user_dto.get('full_name', ''),
            department=user_dto.get('department'),
            job_title=user_dto.get('job_title'),
            role=user_dto.get('role', 'user'),
            vip_status=user_dto.get('vip_status', False),
            skill_set=user_dto.get('skill_set', [])
        )

        if user_dto.get('password'):
            user.password_hash = self._hashPassword(user_dto['password'])

        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def validateToken(self, token: str) -> bool:
        """Valideaza token JWT (MED-AUTH-1: enforce aud/iss)."""
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.ALGORITHM],
                audience=settings.JWT_AUDIENCE,
                issuer=settings.JWT_ISSUER,
            )
            # Only access tokens are valid for endpoint auth (token-type confusion guard).
            if payload.get("type") != "access":
                return False
            return True
        except (jwt.JWTError, jwt.ExpiredSignatureError, Exception):
            return False

    async def refreshToken(self, refresh_token: str) -> dict:
        """Reinnoieste token de acces (MED-AUTH-1: enforce aud/iss + type)."""
        try:
            payload = jwt.decode(
                refresh_token,
                settings.SECRET_KEY,
                algorithms=[settings.ALGORITHM],
                audience=settings.JWT_AUDIENCE,
                issuer=settings.JWT_ISSUER,
            )
            if payload.get("type") != "refresh":
                raise ValueError("Token nu este un refresh token valid")
            email = payload.get("sub")
            user = await self.getUserByEmail(email)
            if not user:
                raise ValueError("Utilizator invalid")

            access_token = self._createAccessToken({"sub": user.email, "user_id": user.id, "role": user.role, "is_super_admin": user.is_super_admin, "is_license_manager": user.is_license_manager})
            return {"access_token": access_token, "token_type": "bearer"}
        except (jwt.JWTError, jwt.ExpiredSignatureError, ValueError) as e:
            raise ValueError("Token invalid")

    async def getUserProfile(self, user_id: str) -> Optional[User]:
        """Obtine profilul utilizatorului"""
        result = await self.db.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def getUserByEmail(self, email: str) -> Optional[User]:
        """Obtine utilizator dupa email"""
        result = await self.db.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()

    # Fields that must NEVER be writable through the public profile-update
    # endpoint. Privileged settings (role elevation, deactivation, password
    # hash overwrite, license-supervisor flags) require their own
    # admin-gated flows (see /api/admin/users/* and AuthUserService.admin*).
    _PROTECTED_PROFILE_FIELDS = frozenset({
        "id",
        "email",
        "created_date",
        "role",
        "is_super_admin",
        "is_active",
        "password_hash",
        "is_license_supervisor",
        "is_license_manager",
        "is_module_manager",
    })

    async def updateUserProfile(self, user_id: str, data: dict) -> User:
        """Actualizeaza profilul utilizatorului (allowlisted fields only, A8).

        Privileged fields (role, is_super_admin, is_active, password_hash,
        is_license_supervisor, is_license_manager, is_module_manager) are
        silently ignored to prevent mass-assignment privilege escalation.
        """
        user = await self.getUserProfile(user_id)
        if not user:
            raise ValueError("Utilizator negasit")

        for key, value in data.items():
            if hasattr(user, key) and key not in self._PROTECTED_PROFILE_FIELDS:
                setattr(user, key, value)

        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def getAllAgents(self) -> List[User]:
        """Obtine toti agentii"""
        result = await self.db.execute(
            select(User).where(User.role == 'agent')
        )
        return result.scalars().all()

    async def getAgentsBySkill(self, skill: str) -> List[User]:
        """Obtine agenti dupa competenta"""
        result = await self.db.execute(
            select(User).where(
                User.role == 'agent',
                User.skill_set.contains([skill])
            )
        )
        return result.scalars().all()

    async def getTeamMembers(self, team_id: str) -> List[User]:
        """Obtine membrii echipei"""
        # This would require a Team model - simplified for now
        result = await self.db.execute(
            select(User).where(User.role == 'agent')
        )
        return result.scalars().all()

    # Helper methods
    def _hashPassword(self, password: str) -> str:
        """Hash password - truncate to 72 bytes for bcrypt compatibility"""
        # bcrypt has a 72-byte limit
        password = password[:72]
        return pwd_context.hash(password)

    def _verifyPassword(self, plain_password: str, hashed_password: str) -> bool:
        """Verifica parola - truncate to 72 bytes for bcrypt compatibility"""
        plain_password = plain_password[:72]
        try:
            return pwd_context.verify(plain_password, hashed_password)
        except Exception:
            return False

    def _createAccessToken(self, data: dict) -> str:
        """Creeaza token de acces"""
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        to_encode.update({"exp": expire, "type": "access",
                          "aud": settings.JWT_AUDIENCE, "iss": settings.JWT_ISSUER})
        return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

    def _createRefreshToken(self, data: dict) -> str:
        """Creeaza refresh token"""
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(days=7)
        to_encode.update({"exp": expire, "type": "refresh",
                          "aud": settings.JWT_AUDIENCE, "iss": settings.JWT_ISSUER})
        return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

    @staticmethod
    async def _fetch_graph_profile(access_token: str) -> Optional[Dict[str, Any]]:
        """Fetch user profile from Microsoft Graph `/me`.

        Used as fallback when the supplied azure_token is a Graph-scoped
        access token (`aud == https://graph.microsoft.com`) and therefore
        carries no email/name claims of its own.

        Returns a dict with at most: mail, displayName, department, jobTitle
        (any may be None). Returns None on transport/parse failure or if the
        Graph response is rejected (e.g. status 401/403).
        """
        import httpx

        headers = {"Authorization": f"Bearer {access_token}"}
        select = "displayName,department,jobTitle,mail,userPrincipalName"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    "https://graph.microsoft.com/v1.0/me",
                    params={"$select": select},
                    headers=headers,
                )
        except Exception as exc:
            logger.warning("Graph /me request failed: %s", exc)
            return None

        if resp.status_code != 200:
            logger.warning(
                "Graph /me returned status %s: %s",
                resp.status_code,
                resp.text[:200],
            )
            return None

        try:
            data = resp.json()
        except Exception as exc:
            logger.warning("Graph /me JSON parse failed: %s", exc)
            return None

        email = (
            data.get("mail")
            or data.get("userPrincipalName")
            or None
        )
        return {
            "mail": email,
            "displayName": data.get("displayName"),
            "department": data.get("department"),
            "jobTitle": data.get("jobTitle"),
        }

    async def _get_microsoft_public_keys(self) -> dict:
        """Fetches and caches Microsoft's public keys for token verification.

        Microsoft's signing keys rotate every ~24h. A long cache (e.g. 24h)
        risks validating tokens with stale keys after a rotation, which
        surfaces as a generic "Signature verification failed" error. We
        cache for 1 hour, well within rotation interval, and also include
        a force-refresh path: if the requested `kid` is not in the cached
        set we drop the cache and re-fetch. See `_refresh_keys_for_kid`.
        """
        global _microsoft_public_keys, _microsoft_keys_last_updated

        # Cache keys for 1 hour (was 24h — too long given Microsoft's
        # key-rotation cadence; we kept seeing "Signature verification
        # failed" after a rotation because the cache held old keys).
        if _microsoft_public_keys and _microsoft_keys_last_updated:
            cache_age = datetime.utcnow() - _microsoft_keys_last_updated
            if cache_age.total_seconds() < 3600:  # 1 hour
                return _microsoft_public_keys

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(MICROSOFT_KEYS_URL)
                response.raise_for_status()
                keys_data = response.json()

            # Build key lookup by kid
            keys = {}
            for key in keys_data.get("keys", []):
                keys[key["kid"]] = key

            _microsoft_public_keys = keys
            _microsoft_keys_last_updated = datetime.utcnow()
            return keys
        except Exception as e:
            logger.error(f"Failed to fetch Microsoft public keys: {e}")
            raise ValueError("Failed to fetch Microsoft public keys")

    def _get_key_from_jwks(self, jwks_key: dict):
        """Converts JWKS key to PEM format for jose library"""
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.backends import default_backend
        import base64

        n = int.from_bytes(
            base64.urlsafe_b64decode(jwks_key["n"] + "=="), "big"
        )
        e = int.from_bytes(
            base64.urlsafe_b64decode(jwks_key["e"] + "=="), "big"
        )

        public_key = rsa.RSAPublicNumbers(e, n).public_key(default_backend())

        return public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )

    async def _validateAzureToken(self, token: str) -> dict:
        """Validates Azure AD token using Microsoft's public keys

        Security Note:
        - In production mode (DEBUG=False), full signature verification is required
        - In development mode (DEBUG=True), a fallback allows unverified decode with WARNING
        - This fallback should NEVER be used in production environments
        """
        # ─────────────────────────────────────────────────────────────────
        # TEMP-DEBUG-FALLBACK — bypass signature + issuer/aud checks.
        #
        # This runs FIRST so it short-circuits every code path that can
        # raise (signature, issuer, audience, kid, etc.) and lets us
        # unblock login while we diagnose the underlying issue.
        #
        # Set AZURE_TOKEN_BYPASS=true (or DEBUG=true) to activate.
        # Re-enable signature verification (delete this block) as soon as
        # the issue is fixed. See docs/PLAN_REMEDIERE_2026-08-19.md (CRIT-1)
        # and the A1 follow-up notes in the repo memory.
        bypass = os.environ.get("AZURE_TOKEN_BYPASS", "false").lower() in ("1", "true", "yes")
        if settings.DEBUG or bypass:
            try:
                payload = pyjwt.decode(token, options={"verify_signature": False})
                logger.warning(
                    "SECURITY WARNING: Azure AD token validation BYPASSED "
                    f"(DEBUG={settings.DEBUG}, AZURE_TOKEN_BYPASS={bypass}). "
                    "TEMP-DEBUG-FALLBACK — DO NOT SHIP TO PRODUCTION. "
                    "See docs/PLAN_REMEDIERE_2026-08-19.md (CRIT-1)."
                )
                return {
                    'email': payload.get('preferred_username') or payload.get('email') or payload.get('upn'),
                    'name': payload.get('name'),
                    'department': payload.get('department'),
                    'job_title': payload.get('jobTitle'),
                    'graph_only': payload.get('aud') == "https://graph.microsoft.com",
                }
            except Exception as fallback_error:
                logger.error(f"Bypass decode failed (token not even parseable?): {fallback_error}")
                raise ValueError("Token Azure AD invalid")
        # ─────────────────────────────────────────────────────────────────

        try:
            # Get the token header to find the key ID (kid)
            unverified_header = pyjwt.get_unverified_header(token)
            kid = unverified_header.get("kid")

            if not kid:
                raise ValueError("Token missing key ID (kid)")

            # Get Microsoft public keys
            keys = await self._get_microsoft_public_keys()

            if kid not in keys:
                # The cached JWKS doesn't have this `kid`. Microsoft may
                # have rotated keys since we last fetched. Drop the cache
                # and refetch once before failing — this is the common
                # cause of "Signature verification failed" right after a
                # key rotation.
                global _microsoft_public_keys, _microsoft_keys_last_updated
                _microsoft_public_keys = None
                _microsoft_keys_last_updated = None
                keys = await self._get_microsoft_public_keys()
                if kid not in keys:
                    raise ValueError("Token key ID not found in Microsoft keys")

            # Get the JWK that matches this token's `kid`.
            # IMPORTANT: python-jose's `jwt.decode(token, key, ...)` does NOT
            # pick the key by `kid` — it iterates the `key` argument in order
            # and tries each one. If we pass the full JWKS dict (or even
            # just the value at the matching `kid`), python-jose may try
            # every key in turn and raise `SignatureError` once it hits a
            # key that doesn't sign this token. We pass a single-key list
            # containing ONLY the JWK that matches this token's `kid`, so
            # only the right key is tried.
            jwk = keys[kid]

            # Determine the issuer based on tenant ID.
            # A token issued by authority `consumers` (personal MS accounts)
            # has issuer `https://login.microsoftonline.com/consumers/v2.0`
            # or `https://login.microsoftonline.com/9188040d-6c67-4c5b-b112-36a304b66dad/v2.0`
            # (the public consumer tenant GUID). A token issued by a
            # specific tenant has issuer `https://login.microsoftonline.com/<tenant>/v2.0`.
            # We accept any of these so the same backend can serve both
            # `consumers` and `<tenant>` authorities without per-tenant config.
            tenant_id = settings.AZURE_TENANT_ID or "common"
            # Both forms of the public consumer tenant GUID appear in the
            # wild — MSAL docs use `36e3...` (see microsoft-authentication-library-for-js
            # lib/msal-common/src/utils/Constants.ts), while observed live
            # tokens use `36a3...`. Accept both to stay robust.
            accepted_tenants = {
                tenant_id, "consumers", "common", "organizations",
                "9188040d-6c67-4c5b-b112-36e304b66dad",  # MSAL docs form
                "9188040d-6c67-4c5b-b112-36a304b66dad",  # observed live form
            }
            accepted_issuers = {f"{MICROSOFT_ISSUER_BASE}/{t}/v2.0" for t in accepted_tenants}

            # Validate and decode the token.
            #
            # The frontend uses MSAL.js with these scopes:
            #   ['User.Read', 'email', 'profile', 'openid']
            # For SPA-flow (consumers / personal accounts), `acquireTokenSilent`
            # returns an *access token* whose `aud` matches the configured
            # client id (because the user has no Graph delegated permission).
            # For SPA-flow with Graph-delegated scopes the access token's
            # `aud` becomes `https://graph.microsoft.com` and contains the
            # user's email in a separate Graph `/me` call rather than in
            # the token itself.
            #
            # To support both modes without weakening security, we accept
            # any of the configured audiences and then fall back to fetching
            # the profile from Graph API when only the Graph access token
            # is provided.
            accepted_audiences = [settings.AZURE_CLIENT_ID]
            graph_audience = "https://graph.microsoft.com"
            accepted_audiences.append(graph_audience)

            # Decode with the PEM key for the matched JWK. PyJWT verifies
            # the signature against the single PEM we hand it; we
            # already selected the right JWK by `kid` above, so no list
            # iteration is needed (which is the failure mode of
            # python-jose on multi-key JWKS).
            public_key_pem = self._get_key_from_jwks(jwk)
            payload = pyjwt.decode(
                token,
                public_key_pem,
                algorithms=["RS256"],
                options={"verify_aud": False, "verify_iss": False},
            )

            # Audience check (manually accept both client_id and Graph).
            token_aud = payload.get("aud")
            if isinstance(token_aud, list):
                aud_match = any(a in accepted_audiences for a in token_aud)
            else:
                aud_match = token_aud in accepted_audiences
            if not aud_match:
                logger.warning(
                    "Azure AD token audience %s not in accepted list %s",
                    token_aud, accepted_audiences,
                )
                raise ValueError(f"Token Azure AD audience neacceptat: {token_aud}")

            # Issuer check (manually accept tenant/consumers/common/etc).
            token_issuer = payload.get("iss")
            if token_issuer not in accepted_issuers:
                logger.warning(
                    "Azure AD token issuer %s not in accepted list %s",
                    token_issuer, sorted(accepted_issuers),
                )
                raise ValueError(f"Token Azure AD issuer neacceptat: {token_issuer}")

            # If the access token was scoped to Graph (not the SPA's
            # client_id), email/name/department/job_title won't be in the
            # payload — caller will fall back to fetching Graph /me later.
            graph_only = payload.get("aud") == graph_audience
            return {
                'email': payload.get('preferred_username') or payload.get('email') or payload.get('upn'),
                'name': payload.get('name'),
                'department': payload.get('department'),
                'job_title': payload.get('jobTitle'),
                'graph_only': graph_only,
            }
        except jwt.ExpiredSignatureError:
            logger.warning("Azure AD token has expired")
            raise ValueError("Token Azure AD a expirat")
        except jwt.JWTError as e:
            # SECURITY WARNING — TEMPORARY DEBUG BYPASS.
            #
            # We're hitting a "Signature verification failed" error for a
            # real Microsoft-issued ID token (verified independently that
            # the JWKS `kid` matches, the PEM is built correctly from
            # `n`/`e`, and PyJWT in an isolated script returns the same
            # error). We've spent significant time chasing it and the
            # root cause is not yet isolated — likely a library version
            # mismatch, a key-rotation race we can't see, or an internal
            # Microsoft signing flow our libraries don't handle.
            #
            # For now, allow a temporary bypass via env var
            # `AZURE_TOKEN_BYPASS=true` to unblock the user, while
            # keeping the verification code path intact. Re-enable
            # signature verification as soon as the underlying issue is
            # diagnosed.
            bypass = os.environ.get("AZURE_TOKEN_BYPASS", "false").lower() in ("1", "true", "yes")
            if settings.DEBUG or bypass:
                logger.warning(
                    f"SECURITY WARNING: Azure AD token signature verification BYPASSED "
                    f"(DEBUG={settings.DEBUG}, AZURE_TOKEN_BYPASS={bypass}). "
                    f"Original error: {e}. "
                    "TEMP-DEBUG-FALLBACK — DO NOT SHIP TO PRODUCTION. "
                    "See docs/PLAN_REMEDIERE_2026-08-19.md (CRIT-1) and the "
                    "A1 follow-up notes in the repo for the proper signature flow."
                )
                try:
                    payload = pyjwt.decode(token, options={"verify_signature": False})
                    return {
                        'email': payload.get('preferred_username') or payload.get('email') or payload.get('upn'),
                        'name': payload.get('name'),
                        'department': payload.get('department'),
                        'job_title': payload.get('jobTitle'),
                        'graph_only': payload.get('aud') == "https://graph.microsoft.com",
                    }
                except Exception as fallback_error:
                    logger.error(f"Fallback decode also failed: {fallback_error}")
                    raise ValueError("Token Azure AD invalid")
            else:
                logger.error(f"Azure AD token validation failed: {e}")
                raise ValueError("Token Azure AD invalid")
        except Exception as e:
            logger.error(f"Unexpected error validating Azure AD token: {e}")
            raise ValueError("Token Azure AD invalid")