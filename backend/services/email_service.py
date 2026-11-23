"""
Email Notification Service
Trimite notificari pe email folosind SMTP configurat din admin panel.
"""
import smtplib
import ssl
import json
import os
import re
import logging
import asyncio
import html
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
import email.encoders
from typing import Optional, Dict, Any, List
from pathlib import Path

logger = logging.getLogger(__name__)


def _coerce_base_url(value) -> str:
    """Returneaza un base URL valid (http/https) sau sir gol.

    Blocheaza valori invalide precum 'casitoadere@gmail.com' — daca valoarea
    nu incepe cu http:// sau https://, este ignorata, nu concatenata in linkuri.
    """
    v = (value or "").strip()
    return v.rstrip("/") if re.match(r"^https?://", v, re.I) else ""

DATA_DIR = Path(__file__).parent.parent / "data"
EMAIL_SETTINGS_FILE = DATA_DIR / "email_settings.json"
PORTAL_SETTINGS_FILE = DATA_DIR / "portal_settings.json"


def get_site_name() -> str:
    """Citeste numele site-ului din portal_settings.json"""
    try:
        if PORTAL_SETTINGS_FILE.exists():
            with open(PORTAL_SETTINGS_FILE, 'r', encoding='utf-8') as f:
                portal_settings = json.load(f)
                return portal_settings.get("site", {}).get("siteName", "") or portal_settings.get("site", {}).get("name", "Portal")
    except Exception as e:
        logger.error(f"Eroare la citirea numelui site-ului: {e}")
    return "Portal"


def load_email_settings() -> Dict[str, Any]:
    """Incarca setarile de email din fisierul JSON"""
    try:
        if EMAIL_SETTINGS_FILE.exists():
            with open(EMAIL_SETTINGS_FILE, 'r', encoding='utf-8') as f:
                settings = json.load(f)
                # Backfill defaults for legacy files
                if "verify_ssl" not in settings:
                    settings["verify_ssl"] = True  # CHANGED (CRIT-6): default True for TLS cert validation
                return settings
    except Exception as e:
        logger.error(f"Eroare la citirea setarilor email: {e}")
    return {
        "enabled": False,
        "smtp_host": "",
        "smtp_port": 587,
        "smtp_user": "",
        "smtp_password": "",
        "smtp_from_email": "",
        "smtp_from_name": get_site_name(),
        "use_tls": True,
        "use_ssl": False,
        "verify_ssl": True,    # CHANGED (CRIT-6): default True. Disable from UI per-server if needed.
        "enabled_users": [],   # Lista de email-uri care primesc notificari
        "disabled_users": []   # Utilizatori explicit dezactivati de admin (nu se re-adauga automat)
    }


async def load_email_settings_with_db(db) -> Dict[str, Any]:
    """Like load_email_settings() but merges encrypted SMTP credentials
    from the secret_store when present.

    CRIT-2 follow-up: the migration script (`migrate_email_creds.py`)
    blanks `smtp_user` / `smtp_password` in the JSON after copying them
    into the encrypted store. To keep all existing send paths working
    AFTER the migration runs, this function overlays any non-empty
    values from `secrets_store` onto the JSON-loaded settings.

    For paths that call `load_email_settings()` synchronously (no DB
    session in scope), fall back to env-var read — SMTP_USER /
    SMTP_PASSWORD env vars. This keeps the 2FA + temp-password paths
    functional in environments that haven't migrated yet, while the
    JSON + secret_store hybrid is the production target.
    """
    settings = load_email_settings()

    # 1) Try encrypted store first (the new path, post-CRIT-2 migration).
    try:
        from services.secret_store import get_secret
        smtp_user_secret = await get_secret(db, "smtp_user")
        smtp_password_secret = await get_secret(db, "smtp_password")
        if smtp_user_secret:
            settings["smtp_user"] = smtp_user_secret
        if smtp_password_secret:
            settings["smtp_password"] = smtp_password_secret
    except Exception as e:
        # secret_store requires MODULE_1_LICENSE_KEY_SECRET — dacă
        # not configured, just fall through to JSON / env-var fallback.
        logger.debug(f"secret_store lookup skipped: {e}")

    # 2) If still empty, try env-var fallback. Lets ops set credentials
    #    via docker-compose without writing to the JSON file.
    if not settings.get("smtp_user"):
        env_user = os.environ.get("SMTP_USER", "").strip()
        if env_user:
            settings["smtp_user"] = env_user
    if not settings.get("smtp_password"):
        env_pw = os.environ.get("SMTP_PASSWORD", "").strip()
        if env_pw:
            settings["smtp_password"] = env_pw

    return settings


def save_email_settings(settings: Dict[str, Any]):
    """Salveaza setarile de email"""
    DATA_DIR.mkdir(exist_ok=True)
    with open(EMAIL_SETTINGS_FILE, 'w', encoding='utf-8') as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)


def is_user_email_enabled(user_email: str) -> bool:
    """Verifica daca un utilizator are notificarile email activate"""
    settings = load_email_settings()
    if not settings.get("enabled", False):
        return False
    enabled_users = settings.get("enabled_users", [])
    return user_email in enabled_users


def auto_enable_user_email(user_email: str):
    """Adauga automat un utilizator la lista de notificari email daca nu exista deja
    si nu a fost explicit dezactivat de admin."""
    if not user_email:
        return
    try:
        settings = load_email_settings()
        disabled_users = settings.get("disabled_users", [])
        if user_email in disabled_users:
            # Userul a fost explicit dezactivat de admin - nu il re-adaugam
            return
        enabled_users = settings.get("enabled_users", [])
        if user_email not in enabled_users:
            enabled_users.append(user_email)
            settings["enabled_users"] = enabled_users
            save_email_settings(settings)
            logger.info(f"Auto-enabled email notifications for: {user_email}")
    except Exception as e:
        logger.error(f"Error auto-enabling email for {user_email}: {e}")


def build_notification_email_html(title: str, message: str, ticket_id: Optional[str] = None, 
                                   notification_type: str = "info", base_url: str = "",
                                   site_name: str = "", link_url: Optional[str] = None,
                                   link_label: str = "Deschide tichetul") -> str:
    """Construieste HTML-ul pentru email-ul de notificare — identic cu template-ul form-share.

    PATCH 7: `link_url` (optional) suprascrie linkul implicit
    `{base_url}/TicketDetails?ticketId=...` — folosit pentru notificarile
    catre vendori, care primesc link catre portalul tert (`/ticket/{id}`).

    `link_label` (2026-11-16): textul butonului CTA — „Deschide tichetul"
    implicit; pentru formulare se pasa „Deschide formularul".
    """
    if not site_name:
        site_name = get_site_name()

    # Culori si gradient per tip notificare
    type_config = {
        "info":    {"color": "#3B82F6", "bg": "#EFF6FF", "gradient": "#3B82F6, #6366F1", "icon": "🔔", "label": "Notificare"},
        "success": {"color": "#10B981", "bg": "#ECFDF5", "gradient": "#10B981, #059669", "icon": "✅", "label": "Succes"},
        "warning": {"color": "#D97706", "bg": "#FFFBEB", "gradient": "#F59E0B, #D97706", "icon": "⚠️", "label": "Atentie"},
        "error":   {"color": "#DC2626", "bg": "#FEF2F2", "gradient": "#EF4444, #DC2626", "icon": "🚨", "label": "Alerta"},
    }
    tm = type_config.get(notification_type, type_config["info"])

    # Build CTA button section (ticket link) — identical to form-share button
    ticket_section = ""
    if link_url:
        ticket_url = link_url
    elif ticket_id and base_url:
        ticket_url = f"{base_url}/TicketDetails?ticketId={ticket_id}"
    else:
        ticket_url = ""
    if ticket_url:
        ticket_section = f"""
            <!-- CTA Button - Outlook VML + modern fallback -->
            <tr><td style='padding:8px 0 28px;' align='center'>
              <!--[if mso]>
              <v:roundrect xmlns:v='urn:schemas-microsoft-com:vml' xmlns:w='urn:schemas-microsoft-com:office:word'
                href='{ticket_url}' style='height:56px;width:280px;v-text-anchor:middle;' arcsize='18%'
                stroke='f' fillcolor='{tm["color"]}'>
                <w:anchorlock/>
                <center style='color:#ffffff;font-family:sans-serif;font-size:18px;font-weight:800;
                               text-decoration:none;'>{link_label} &#x2192;</center>
              </v:roundrect>
              <![endif]--><!--[if !mso]><!-->
              <table role='presentation' cellpadding='0' cellspacing='0' style='margin:0 auto;'>
                <tr>
                  <!-- 2026-11-02 rebutonare: fundal+padding pe TD (clienții dark
                  elimină padding-ul de pe <a inline-block> → buton tăiat) -->
                  <td bgcolor='{tm["color"]}' style='background-color:{tm["color"]};background:{tm["color"]};
                             border-radius:12px;padding:14px 36px;' align='center'>
                    <a href='{ticket_url}' target='_blank'
                       style='display:inline-block;padding:0;color:#ffffff;
                              font-size:18px;font-weight:800;text-decoration:none;
                              letter-spacing:0.2px;white-space:nowrap;line-height:1.2;
                              font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                      {link_label} &rarr;
                    </a>
                  </td>
                </tr>
              </table>
              <!--<![endif]-->
              <p style='margin:14px 0 0;font-size:12px;color:#94A3B8;text-align:center;
                        font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                Sau copiaza link-ul:
                <a href='{ticket_url}' style='color:#64748B;word-break:break-all;'>{ticket_url}</a>
              </p>
            </td></tr>"""

    html = f"""<!DOCTYPE html>
<html lang='ro' xmlns='http://www.w3.org/1999/xhtml'>
<head>
  <meta charset='UTF-8'>
  <meta name='viewport' content='width=device-width,initial-scale=1.0'>
  <meta http-equiv='X-UA-Compatible' content='IE=edge'>
  <meta name='color-scheme' content='light'>
  <meta name='supported-color-schemes' content='light'>
  <title>{site_name}</title>
  <!--[if mso]><noscript><xml><o:OfficeDocumentSettings><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml></noscript><![endif]-->
</head>
<body style='margin:0;padding:0;background-color:#F1F5F9;color-scheme:light;' bgcolor='#F1F5F9'>
<table role='presentation' width='100%' cellpadding='0' cellspacing='0' style='background-color:#F1F5F9;'>
  <tr><td style='padding:32px 12px;' align='center'>
    <table role='presentation' width='100%' style='max-width:600px;' cellpadding='0' cellspacing='0'>

      <!-- Header -->
      <tr>
        <td bgcolor='{tm["gradient"].split(",")[0].strip()}' style='background-color:{tm["gradient"].split(",")[0].strip()};background-image:linear-gradient(135deg,{tm["gradient"]});padding:36px 32px 28px;text-align:center;
                   border-radius:16px 16px 0 0;'>
          <p style='font-size:44px;line-height:1;margin:0 0 12px;'>{tm["icon"]}</p>
          <h1 style='color:#ffffff;margin:0 0 4px;font-size:24px;font-weight:800;letter-spacing:-0.5px;
                     font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>{site_name}</h1>
          <p style='color:rgba(255,255,255,0.88);margin:0;font-size:14px;font-weight:500;
                    font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
            {tm["label"]}
          </p>
        </td>
      </tr>

      <!-- Body -->
      <tr>
        <td bgcolor='#ffffff' style='background-color:#ffffff;background:#ffffff;padding:32px;border-radius:0 0 16px 16px;
                   box-shadow:0 8px 32px rgba(0,0,0,0.10);'>
          <table role='presentation' width='100%' cellpadding='0' cellspacing='0'>

            <!-- Type badge -->
            <tr><td style='padding:0 0 20px;'>
              <span style='display:inline-block;padding:5px 14px;background:{tm["bg"]};color:{tm["color"]};
                           border:1px solid {tm["color"]};border-radius:999px;
                           font-size:11px;font-weight:800;letter-spacing:0.8px;text-transform:uppercase;
                           font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                {tm["icon"]} {tm["label"]}
              </span>
            </td></tr>

            <!-- Notification card -->
            <tr><td style='padding:0 0 24px;'>
              <table role='presentation' width='100%' cellpadding='0' cellspacing='0'
                     bgcolor='{tm["bg"]}'
                     style='border:1px solid #E2E8F0;border-left:5px solid {tm["color"]};
                            background:{tm["bg"]};border-radius:0 12px 12px 0;'>
                <tr><td style='padding:20px 24px;'>
                  <h2 style='margin:0 0 8px;font-size:22px;font-weight:800;color:#0F172A;line-height:1.3;
                             font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    {title}
                  </h2>
                  <p style='margin:0;font-size:14px;color:#475569;line-height:1.7;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    {message}
                  </p>
                </td></tr>
              </table>
            </td></tr>

            {ticket_section}

            <!-- Divider -->
            <tr><td style='border-top:1px solid #E2E8F0;font-size:0;padding:0;'>&nbsp;</td></tr>

            <!-- Footer -->
            <tr><td style='padding:20px 0 0;text-align:center;'>
              <p style='margin:0;font-size:12px;color:#94A3B8;line-height:1.6;
                        font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                Acest email a fost trimis automat de <strong>{site_name}</strong>.<br>
                Daca nu doriti sa primiti astfel de notificari, contactati administratorul.
              </p>
            </td></tr>

          </table>
        </td>
      </tr>
    </table>
  </td></tr>
</table>
</body>
</html>"""
    return html


def _send_email_sync(smtp_host: str, smtp_port: int, smtp_user: str, smtp_password: str,
                     from_email: str, from_name: str, to_email: str,
                     use_tls: bool, use_ssl: bool, msg, verify_ssl: bool = True) -> bool:
    """Trimite email sincron (apelat din thread separat)

    verify_ssl=False: util pentru servere SMTP interne (pe IP) unde certificatul
    nu e emis pentru hostname. Recomandat DOAR pentru servere din retea privata.
    """
    try:
        if use_ssl:
            context = ssl.create_default_context()
            if not verify_ssl:
                context.check_hostname = False
                context.verify_mode = ssl.CERT_NONE
            server = smtplib.SMTP_SSL(smtp_host, smtp_port, context=context, timeout=60)
        else:
            server = smtplib.SMTP(smtp_host, smtp_port, timeout=60)
            server.ehlo()
            if use_tls:
                context = ssl.create_default_context()
                if not verify_ssl:
                    context.check_hostname = False
                    context.verify_mode = ssl.CERT_NONE
                server.starttls(context=context)
                server.ehlo()
        
        server.login(smtp_user, smtp_password)
        server.send_message(msg)
        server.quit()
        
        logger.info(f"✅ Email trimis catre {to_email}")
        return True
        
    except smtplib.SMTPAuthenticationError as e:
        logger.error(f"❌ Autentificare SMTP esuata: {e}")
        return False
    except smtplib.SMTPException as e:
        logger.error(f"❌ Eroare SMTP la trimitere catre {to_email}: {e}")
        return False
    except Exception as e:
        logger.error(f"❌ Eroare generala la trimitere email catre {to_email}: {e}")
        return False


async def send_email_notification(to_email: str, title: str, message: str,
                                   ticket_id: Optional[str] = None,
                                   notification_type: str = "info",
                                   db=None,
                                   link_url: Optional[str] = None,
                                   attachments: Optional[List[Dict[str, Any]]] = None,
                                   link_label: str = "Deschide tichetul") -> bool:
    """
    Trimite un email de notificare.
    Returneaza True daca a fost trimis cu succes, False altfel.

    PATCH 7: `link_url` (optional) — link personalizat in email (ex: portalul
    tert pentru vendori). None = comportament actual (link spre
    `{app_base_url}/TicketDetails?ticketId=...`).

    `link_label` (2026-11-16): textul butonului CTA din email.

    Optional `db` (AsyncSession): when provided, SMTP credentials are
    read from the encrypted secret_store via load_email_settings_with_db
    (CRIT-2 follow-up). When None, falls back to JSON-only — needed
    by Celery tasks where the session may have closed.
    """
    from sqlalchemy.ext.asyncio import AsyncSession as _AsyncSession
    if db is not None and isinstance(db, _AsyncSession):
        settings = await load_email_settings_with_db(db)
    else:
        settings = load_email_settings()

    if not settings.get("enabled", False):
        logger.info(f"[EMAIL] Notificari email dezactivate global - nu se trimite catre {to_email}")
        return False

    if not is_user_email_enabled(to_email):
        logger.info(f"[EMAIL] Utilizatorul {to_email} nu are notificarile email activate - skip")
        return False

    logger.info(f"[EMAIL] Se trimite email catre {to_email}: {title}")
    return await _send_email_with_settings(settings, to_email, title, message, ticket_id, notification_type, link_url=link_url, attachments=attachments, link_label=link_label)


# ==================== Email în fundal (FIX 2026-10-21) ====================
# Cauza măsurată: SMTP live ~1,3 s/email (Gmail TLS). Toate handler-ele care
# trimiteau `await send_email_notification(...)` blocau răspunsul HTTP cu
# latențe tipice ale cronurilor de email. `schedule_email`
# programează trimiterea fire-and-forget cu SESIUNE DB PROPRIE (request-ul se
# poate închide imediat) și un semafor PER EVENT LOOP (max 4 SMTP simultan).
# Semaforul nu poate fi global-simplu: testele/workerul folosesc event loop-uri
# diferite și un asyncio.Lock/Semaphore e legat de loop-ul pe care l-a văzut
# primul („bound to a different event loop"). Per-loop → sigur peste tot.
_EMAIL_BG_CONCURRENCY = 4
_email_bg_semaphores: dict = {}


def _get_email_bg_semaphore() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    sem = _email_bg_semaphores.get(id(loop))
    if sem is None:
        # Curat dict-ul dacă a crescut (loop-uri din teste închise de mult).
        if len(_email_bg_semaphores) > 8:
            _email_bg_semaphores.clear()
        sem = asyncio.Semaphore(_EMAIL_BG_CONCURRENCY)
        _email_bg_semaphores[id(loop)] = sem
    return sem


async def _deliver_scheduled_email(payload: dict) -> None:
    """Lucrează emailul programat: sesiune DB proprie + trimite + log."""
    try:
        from database import AsyncSessionLocal
        async with AsyncSessionLocal() as edb:
            async with _get_email_bg_semaphore():
                await send_email_notification(
                    to_email=payload["to_email"],
                    title=payload["title"],
                    message=payload["message"],
                    ticket_id=payload.get("ticket_id"),
                    notification_type=payload.get("notification_type", "info"),
                    db=edb,
                    link_url=payload.get("link_url"),
                )
    except Exception as exc:  # noqa: BLE001 — niciun email nu poate rupe fluxul
        logger.warning("[EMAIL] scheduled -> %s failed: %s", payload["to_email"], exc)


def schedule_email(to_email: str, title: str, message: str,
                   ticket_id: Optional[str] = None,
                   notification_type: str = "info",
                   link_url: Optional[str] = None) -> bool:
    """Programează trimiterea emailului în fundal (fire-and-forget).

    Returnează True dacă task-ul a fost programat (fără să ruleze încă).
    Sigur de apelat din handler-e HTTP: nu blochează, nu aruncă, eșecurile
    ajung doar în log. Fără loop activ (ex. Celery worker sync) → False.
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        logger.warning("[EMAIL] schedule_email fără event loop activ —apel send_email_notification sincron e necesar")
        return False

    payload = {
        "to_email": to_email,
        "title": title,
        "message": message,
        "ticket_id": ticket_id,
        "notification_type": notification_type,
        "link_url": link_url,
    }
    loop.create_task(_deliver_scheduled_email(payload))
    return True


async def send_test_email_direct(to_email: str, title: str, message: str,
                                  notification_type: str = "success",
                                  db=None) -> dict:
    """
    Trimite un email de test direct, fara a verifica enabled_users.
    Folosit de endpoint-ul test-send.

    Optional `db` (AsyncSession): when provided, SMTP credentials are
    read from the encrypted secret_store via load_email_settings_with_db
    (CRIT-2 follow-up). When None, falls back to JSON-only.
    """
    from sqlalchemy.ext.asyncio import AsyncSession as _AsyncSession
    if db is not None and isinstance(db, _AsyncSession):
        settings = await load_email_settings_with_db(db)
    else:
        settings = load_email_settings()
    
    if not settings.get("enabled", False):
        return {"success": False, "message": "Notificarile email sunt dezactivate. Activeaza-le mai intai."}
    
    smtp_host = settings.get("smtp_host", "")
    smtp_user = settings.get("smtp_user", "")
    
    if not smtp_host or not smtp_user:
        return {"success": False, "message": "SMTP host si user sunt obligatorii. Completeaza configurarea SMTP."}
    
    result = await _send_email_with_settings(settings, to_email, title, message, notification_type=notification_type)
    
    if result:
        return {"success": True, "message": f"Email de test trimis cu succes catre {to_email}"}
    else:
        return {"success": False, "message": "Eroare la trimiterea emailului. Verifica setarile SMTP si testeaza conexiunea."}


async def _send_email_with_settings(settings: Dict[str, Any], to_email: str, title: str,
                                     message: str, ticket_id: Optional[str] = None,
                                     notification_type: str = "info",
                                     link_url: Optional[str] = None,
                                     attachments: Optional[List[Dict[str, Any]]] = None,
                                     link_label: str = "Deschide tichetul") -> bool:
    """Functie interna care trimite emailul efectiv folosind setarile furnizate.

    PATCH 7: `link_url` (optional) — link personalizat (ex: portalul tert).
    None = comportament actual.

# (atașamente opționale multipart/mixed)
    {filename, content(bytes), mimetype}. Prezent → email multipart/mixed
    care conține corpul veche (alternative) + părțile atașate. Fără
    atașamente → structura veche, nemodificată.

    `link_label`: textul butonului CTA (2026-11-16, formulare).
    """
    smtp_host = settings.get("smtp_host", "")
    smtp_port = settings.get("smtp_port", 587)
    smtp_user = settings.get("smtp_user", "")
    smtp_password = settings.get("smtp_password", "")
    from_email = settings.get("smtp_from_email", smtp_user)
    site_name = get_site_name()
    from_name = settings.get("smtp_from_name", site_name)
    use_tls = settings.get("use_tls", True)
    use_ssl = settings.get("use_ssl", False)
    # PATCH 0: validare stricta a base URL-ului — o valoare invalida (ex. o
    # adresa de email scrisa din greseala) nu mai ajunge in linkuri.
    base_url = _coerce_base_url(settings.get("app_base_url")) or os.getenv("APP_BASE_URL", "").rstrip("/")
    if base_url and not re.match(r"^https?://", base_url, re.I):
        base_url = ""  # env fallback invalid — trimite fara link
    
    if not smtp_host or not smtp_user:
        logger.warning("SMTP nu este configurat complet")
        return False
    
    try:
        # Construieste email
        # S3: aparare header-injection — nicio valoare nu poate aduce \r/\n
        # in headerele SMTP (Bcc/CC/X- smuggle); colaps la spatiu.
        safe_subject = " ".join(str(title or "").split())
        safe_to = " ".join(str(to_email or "").split())
        msg = MIMEMultipart("alternative")
        msg['Subject'] = safe_subject
        msg['From'] = f"{from_name} <{from_email}>"
        msg['To'] = safe_to

        # PATCH 7: link_url suprascrie linkul implicit de tichet
        effective_link = link_url if link_url else (
            f"{base_url}/TicketDetails?ticketId={ticket_id}" if ticket_id and base_url else ""
        )

        # Text plain fallback
        plain_text = f"{title}\n\n{message}"
        if effective_link:
            plain_text += f"\n\n{link_label}: {effective_link}"

        # HTML version
        html_content = build_notification_email_html(
            title, message, ticket_id, notification_type, base_url,
            site_name=site_name, link_url=effective_link or None,
            link_label=link_label
        )

        msg.attach(MIMEText(plain_text, "plain", "utf-8"))
        msg.attach(MIMEText(html_content, "html", "utf-8"))

# (atașamente opționale multipart/mixed)
        if attachments:
            mixed = MIMEMultipart("mixed")
            mixed['Subject'] = msg['Subject']
            mixed['From'] = msg['From']
            mixed['To'] = msg['To']
            mixed.attach(msg)
            for att in attachments:
                try:
                    filename = str(att.get("filename") or "attach.bin")
                    content = att.get("content") or b""
                    mimetype = str(att.get("mimetype") or "application/octet-stream")
                    maintype, sep, subtype = mimetype.partition("/")
                    if not sep or not maintype:
                        maintype, subtype = "application", "octet-stream"
                    if maintype == "text":
                        # .ics / text/* — MIMEText (payload str decodabil);
                        # PDF-ul (application/*) rămâne pe ramura veche.
                        body_text = content.decode("utf-8") if isinstance(
                            content, bytes) else str(content)
                        part = MIMEText(body_text, _subtype=subtype or "plain",
                                        _charset="utf-8")
                    else:
                        part = MIMEApplication(content, _subtype=subtype or "octet-stream",
                                               _encoder=email.encoders.encode_base64)
                    for hk, hv in (att.get("headers") or {}).items():
                        try:
                            part.replace_header(hk, hv) if part.get(hk) else part.add_header(hk, hv)
                        except Exception:  # noqa: BLE001
                            part.add_header(hk, hv)
                    part.add_header("Content-Disposition", "attachment",
                                    filename=filename)
                    mixed.attach(part)
                except Exception as att_exc:  # noqa: BLE001 — un atașament nu blochează emailul
                    logger.warning("[EMAIL] atașament %r eșuat: %s", att.get("filename") if isinstance(att, dict) else att, att_exc)
            msg = mixed
        
        # Trimite email in thread separat pentru a nu bloca event loop-ul
        result = await asyncio.to_thread(
            _send_email_sync, smtp_host, smtp_port, smtp_user, smtp_password,
            from_email, from_name, to_email, use_tls, use_ssl, msg, settings.get("verify_ssl", True)
        )
        
        if result:
            logger.info(f"✅ Email trimis catre {to_email}: {title}")
        return result
        
    except Exception as e:
        logger.error(f"❌ Eroare generala la trimitere email catre {to_email}: {e}")
        return False


def _test_smtp_sync(smtp_host: str, smtp_port: int, smtp_user: str, smtp_password: str,
                    use_tls: bool, use_ssl: bool, verify_ssl: bool = True) -> Dict[str, Any]:
    """Testeaza conexiunea SMTP sincron (apelat din thread separat)

    verify_ssl=False: util pentru servere SMTP interne (pe IP).
    """
    try:
        if use_ssl:
            context = ssl.create_default_context()
            if not verify_ssl:
                context.check_hostname = False
                context.verify_mode = ssl.CERT_NONE
            server = smtplib.SMTP_SSL(smtp_host, smtp_port, context=context, timeout=60)
        else:
            server = smtplib.SMTP(smtp_host, smtp_port, timeout=60)
            server.ehlo()
            if use_tls:
                context = ssl.create_default_context()
                if not verify_ssl:
                    context.check_hostname = False
                    context.verify_mode = ssl.CERT_NONE
                server.starttls(context=context)
                server.ehlo()
        
        server.login(smtp_user, smtp_password)
        server.quit()
        
        return {"success": True, "message": f"Conexiunea SMTP la {smtp_host}:{smtp_port} a fost stabilita cu succes!"}
        
    except smtplib.SMTPAuthenticationError:
        return {"success": False, "message": "Autentificare esuata. Verifica user-ul si parola SMTP."}
    except smtplib.SMTPConnectError:
        return {"success": False, "message": f"Nu s-a putut conecta la {smtp_host}:{smtp_port}. Verifica host-ul si portul."}
    except ConnectionRefusedError:
        return {"success": False, "message": f"Conexiune refuzata la {smtp_host}:{smtp_port}. Verifica host-ul si portul."}
    except TimeoutError:
        return {"success": False, "message": f"Timeout la conectarea la {smtp_host}:{smtp_port}. Verifica host-ul si portul."}
    except Exception as e:
        return {"success": False, "message": f"Eroare: {str(e)}"}


async def send_custom_html_email(to_email: str, subject: str, html_content: str, plain_text: str = "",
                                  db=None) -> bool:
    """
    Trimite un email cu HTML personalizat direct.
    Folosit de quiz invitations si alte notificari speciale.
    Nu verifica enabled_users - destinatarul este deja selectat explicit.

    Optional `db` (AsyncSession): when provided, SMTP credentials are
    read from the encrypted secret_store via load_email_settings_with_db
    (CRIT-2 follow-up). When None, falls back to JSON-only.
    """
    from sqlalchemy.ext.asyncio import AsyncSession as _AsyncSession
    if db is not None and isinstance(db, _AsyncSession):
        settings = await load_email_settings_with_db(db)
    else:
        settings = load_email_settings()
    if not settings.get("enabled", False):
        logger.info(f"[EMAIL] Notificari dezactivate global - skip {to_email}")
        return False

    smtp_host = settings.get("smtp_host", "")
    smtp_port = settings.get("smtp_port", 587)
    smtp_user = settings.get("smtp_user", "")
    smtp_password = settings.get("smtp_password", "")
    from_email = settings.get("smtp_from_email", smtp_user)
    site_name = get_site_name()
    from_name = settings.get("smtp_from_name", site_name)
    use_tls = settings.get("use_tls", True)
    use_ssl = settings.get("use_ssl", False)

    if not smtp_host or not smtp_user:
        logger.warning("[EMAIL] SMTP nu este configurat")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"{from_name} <{from_email}>"
        msg["To"] = to_email
        if not plain_text:
            plain_text = subject
        msg.attach(MIMEText(plain_text, "plain", "utf-8"))
        msg.attach(MIMEText(html_content, "html", "utf-8"))

        result = await asyncio.to_thread(
            _send_email_sync, smtp_host, smtp_port, smtp_user, smtp_password,
            from_email, from_name, to_email, use_tls, use_ssl, msg, settings.get("verify_ssl", True)
        )
        return result
    except Exception as e:
        logger.error(f"[EMAIL] Eroare la send_custom_html_email catre {to_email}: {e}")
        return False


async def test_smtp_connection(settings: Dict[str, Any]) -> Dict[str, Any]:
    """Testeaza conexiunea SMTP cu setarile furnizate (non-blocking)"""
    smtp_host = settings.get("smtp_host", "")
    smtp_port = settings.get("smtp_port", 587)
    smtp_user = settings.get("smtp_user", "")
    smtp_password = settings.get("smtp_password", "")
    use_tls = settings.get("use_tls", True)
    use_ssl = settings.get("use_ssl", False)

    if not smtp_host or not smtp_user:
        return {"success": False, "message": "SMTP host si user sunt obligatorii"}

    # Ruleaza testul SMTP in thread separat pentru a nu bloca event loop-ul
    result = await asyncio.to_thread(
        _test_smtp_sync, smtp_host, smtp_port, smtp_user, smtp_password, use_tls, use_ssl, settings.get("verify_ssl", True)
    )
    return result


def get_frontend_url() -> str:
    """Obtine URL-ul frontend-ului din variabilele de mediu sau din email_settings"""
    import os
    url = os.getenv("FRONTEND_URL", "")
    if url:
        return url.rstrip("/")
    # Fallback: foloseste app_base_url din email_settings
    try:
        settings = load_email_settings()
        base_url = settings.get("app_base_url", "").rstrip("/")
        if base_url:
            return base_url
    except Exception:
        pass
    return "http://localhost"


def build_password_reset_email_html(username: str, reset_link: str, site_name: str = "") -> str:
    """
    Construieste HTML-ul pentru email-ul de resetare parola.
    F3: username/site_name sunt html.escape()'d pentru a preveni XSS.
    """
    if not site_name:
        site_name = get_site_name()
    # F3 — escape user-controlled values (site_name is user config, username is user input)
    site_name = html.escape(site_name)
    username = html.escape(username)
    reset_link = html.escape(reset_link, quote=True)

    color = "#667eea"
    bg = "#EFF6FF"
    gradient = "#667eea, #764ba2"

    html_content = f"""<!DOCTYPE html>
<html lang='ro' xmlns='http://www.w3.org/1999/xhtml'>
<head>
  <meta charset='UTF-8'>
  <meta name='viewport' content='width=device-width,initial-scale=1.0'>
  <meta http-equiv='X-UA-Compatible' content='IE=edge'>
  <meta name='color-scheme' content='light'>
  <meta name='supported-color-schemes' content='light'>
  <title>{site_name}</title>
  <!--[if mso]><noscript><xml><o:OfficeDocumentSettings><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml></noscript><![endif]-->
</head>
<body style='margin:0;padding:0;background-color:#F1F5F9;color-scheme:light;' bgcolor='#F1F5F9'>
<table role='presentation' width='100%' cellpadding='0' cellspacing='0' style='background-color:#F1F5F9;'>
  <tr><td style='padding:32px 12px;' align='center'>
    <table role='presentation' width='100%' style='max-width:600px;' cellpadding='0' cellspacing='0'>

      <!-- Header -->
      <tr>
        <td bgcolor='#667eea' style='background-color:#667eea;background-image:linear-gradient(135deg,{gradient});padding:36px 32px 28px;text-align:center;
                   border-radius:16px 16px 0 0;'>
          <p style='font-size:44px;line-height:1;margin:0 0 12px;'>🔐</p>
          <h1 style='color:#ffffff;margin:0 0 4px;font-size:24px;font-weight:800;letter-spacing:-0.5px;
                     font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>{site_name}</h1>
          <p style='color:rgba(255,255,255,0.88);margin:0;font-size:14px;font-weight:500;
                    font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
            Resetare Parola
          </p>
        </td>
      </tr>

      <!-- Body -->
      <tr>
        <td bgcolor='#ffffff' style='background-color:#ffffff;background:#ffffff;padding:32px;border-radius:0 0 16px 16px;
                   box-shadow:0 8px 32px rgba(0,0,0,0.10);'>
          <table role='presentation' width='100%' cellpadding='0' cellspacing='0'>

            <!-- Type badge -->
            <tr><td style='padding:0 0 20px;'>
              <span style='display:inline-block;padding:5px 14px;background:{bg};color:{color};
                           border:1px solid {color};border-radius:999px;
                           font-size:11px;font-weight:800;letter-spacing:0.8px;text-transform:uppercase;
                           font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                🔐 RESETARE PAROLA
              </span>
            </td></tr>

            <!-- Notification card -->
            <tr><td style='padding:0 0 24px;'>
              <table role='presentation' width='100%' cellpadding='0' cellspacing='0'
                     bgcolor='{bg}'
                     style='border:1px solid #E2E8F0;border-left:5px solid {color};
                            background:{bg};border-radius:0 12px 12px 0;'>
                <tr><td style='padding:20px 24px;'>
                  <p style='margin:0 0 8px;font-size:16px;color:#1E293B;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    Salut <strong>{username}</strong>,
                  </p>
                  <p style='margin:0;font-size:14px;color:#475569;line-height:1.7;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    Am primit o solicitare de resetare a parolei pentru contul tau. Pentru a continua, apasa butonul de mai jos.
                  </p>
                </td></tr>
              </table>
            </td></tr>

            <!-- CTA Button - Outlook VML + modern fallback -->
            <tr><td style='padding:8px 0 28px;' align='center'>
              <!--[if mso]>
              <v:roundrect xmlns:v='urn:schemas-microsoft-com:vml' xmlns:w='urn:schemas-microsoft-com:office:word'
                href='{reset_link}' style='height:56px;width:280px;v-text-anchor:middle;' arcsize='18%'
                stroke='f' fillcolor='{color}'>
                <w:anchorlock/>
                <center style='color:#ffffff;font-family:sans-serif;font-size:18px;font-weight:800;
                               text-decoration:none;'>Reseteaza Parola &#x2192;</center>
              </v:roundrect>
              <![endif]--><!--[if !mso]><!-->
              <table role='presentation' cellpadding='0' cellspacing='0' style='margin:0 auto;'>
                <tr>
                  <td bgcolor='{color}' style='background-color:{color};background:{color};
                             border-radius:12px;padding:14px 36px;' align='center'>
                    <a href='{reset_link}' target='_blank'
                       style='display:inline-block;padding:0;color:#ffffff;
                              font-size:18px;font-weight:800;text-decoration:none;
                              letter-spacing:0.2px;white-space:nowrap;line-height:1.2;
                              font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                      Reseteaza Parola &rarr;
                    </a>
                  </td>
                </tr>
              </table>
              <!--<![endif]-->
              <p style='margin:14px 0 0;font-size:12px;color:#94A3B8;text-align:center;
                        font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                Sau copiaza link-ul:
                <a href='{reset_link}' style='color:#64748B;word-break:break-all;'>{reset_link}</a>
              </p>
            </td></tr>

            <!-- Warning -->
            <tr><td style='padding:0 0 24px;'>
              <table role='presentation' width='100%' cellpadding='0' cellspacing='0'
                     bgcolor='#FEF3C7'
                     style='background-color:#FEF3C7;background-image:linear-gradient(135deg,#FEF3C7,#FDE68A);border-left:4px solid #F59E0B;border-radius:0 8px 8px 0;'>
                <tr><td style='padding:16px 20px;'>
                  <p style='margin:0;font-size:13px;color:#B45309;line-height:1.5;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    ⚠️ Link-ul de resetare este valid <strong>1 ora</strong>. Daca nu ai solicitat resetarea parolei, te rugam sa ignori acest email.
                  </p>
                </td></tr>
              </table>
            </td></tr>

            <!-- Divider -->
            <tr><td style='border-top:1px solid #E2E8F0;font-size:0;padding:0;'>&nbsp;</td></tr>

            <!-- Footer -->
            <tr><td style='padding:20px 0 0;text-align:center;'>
              <p style='margin:0;font-size:12px;color:#94A3B8;line-height:1.6;
                        font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                Acest email a fost trimis automat de <strong>{site_name}</strong>.<br>
                Daca nu doriti sa primiti astfel de notificari, contactati administratorul.
              </p>
            </td></tr>

          </table>
        </td>
      </tr>
    </table>
  </td></tr>
</table>
</body>
</html>"""
    return html_content


def build_2fa_code_email_html(username: str, code: str, site_name: str = "") -> str:
    """Construieste HTML-ul pentru email-ul cu cod 2FA. F3: escape user values."""
    if not site_name:
        site_name = get_site_name()
    site_name = html.escape(site_name)
    username = html.escape(username)
    code = html.escape(code)

    color = "#667eea"
    bg = "#EFF6FF"
    gradient = "#667eea, #764ba2"

    html_content = f"""<!DOCTYPE html>
<html lang='ro' xmlns='http://www.w3.org/1999/xhtml'>
<head>
  <meta charset='UTF-8'>
  <meta name='viewport' content='width=device-width,initial-scale=1.0'>
  <meta http-equiv='X-UA-Compatible' content='IE=edge'>
  <meta name='color-scheme' content='light'>
  <meta name='supported-color-schemes' content='light'>
  <title>{site_name}</title>
  <!--[if mso]><noscript><xml><o:OfficeDocumentSettings><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml></noscript><![endif]-->
</head>
<body style='margin:0;padding:0;background-color:#F1F5F9;color-scheme:light;' bgcolor='#F1F5F9'>
<table role='presentation' width='100%' cellpadding='0' cellspacing='0' style='background-color:#F1F5F9;'>
  <tr><td style='padding:32px 12px;' align='center'>
    <table role='presentation' width='100%' style='max-width:600px;' cellpadding='0' cellspacing='0'>

      <!-- Header -->
      <tr>
        <td bgcolor='#667eea' style='background-color:#667eea;background-image:linear-gradient(135deg,{gradient});padding:36px 32px 28px;text-align:center;
                   border-radius:16px 16px 0 0;'>
          <p style='font-size:44px;line-height:1;margin:0 0 12px;'>🔐</p>
          <h1 style='color:#ffffff;margin:0 0 4px;font-size:24px;font-weight:800;letter-spacing:-0.5px;
                     font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>{site_name}</h1>
          <p style='color:rgba(255,255,255,0.88);margin:0;font-size:14px;font-weight:500;
                    font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
            Cod de Verificare
          </p>
        </td>
      </tr>

      <!-- Body -->
      <tr>
        <td bgcolor='#ffffff' style='background-color:#ffffff;background:#ffffff;padding:32px;border-radius:0 0 16px 16px;
                   box-shadow:0 8px 32px rgba(0,0,0,0.10);'>
          <table role='presentation' width='100%' cellpadding='0' cellspacing='0'>

            <!-- Type badge -->
            <tr><td style='padding:0 0 20px;'>
              <span style='display:inline-block;padding:5px 14px;background:{bg};color:{color};
                           border:1px solid {color};border-radius:999px;
                           font-size:11px;font-weight:800;letter-spacing:0.8px;text-transform:uppercase;
                           font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                🔐 VERIFICARE
              </span>
            </td></tr>

            <!-- Notification card -->
            <tr><td style='padding:0 0 24px;'>
              <table role='presentation' width='100%' cellpadding='0' cellspacing='0'
                     bgcolor='{bg}'
                     style='border:1px solid #E2E8F0;border-left:5px solid {color};
                            background:{bg};border-radius:0 12px 12px 0;'>
                <tr><td style='padding:20px 24px;'>
                  <p style='margin:0 0 8px;font-size:16px;color:#1E293B;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    Salut <strong>{username}</strong>,
                  </p>
                  <p style='margin:0 0 20px;font-size:14px;color:#475569;line-height:1.7;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    Codul tau de verificare pentru autentificarea in 2 factori este:
                  </p>
                  <table role='presentation' cellpadding='0' cellspacing='0' style='margin:0 auto;'>
                    <tr><td bgcolor='#F1F5F9' style='padding:16px 40px;background:#F1F5F9;border:2px dashed {color};border-radius:12px;text-align:center;'>
                      <span style='font-size:36px;font-weight:700;letter-spacing:8px;color:#1E293B;font-family:monospace;'>
                        {code}
                      </span>
                    </td></tr>
                  </table>
                </td></tr>
              </table>
            </td></tr>

            <!-- Warning -->
            <tr><td style='padding:0 0 24px;'>
              <table role='presentation' width='100%' cellpadding='0' cellspacing='0'
                     bgcolor='#FEF3C7'
                     style='background-color:#FEF3C7;background-image:linear-gradient(135deg,#FEF3C7,#FDE68A);border-left:4px solid #F59E0B;border-radius:0 8px 8px 0;'>
                <tr><td style='padding:16px 20px;'>
                  <p style='margin:0;font-size:13px;color:#B45309;line-height:1.5;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    ⚠️ Codul este valid <strong>5 minute</strong>. Nu-l partaja cu nimeni.
                  </p>
                </td></tr>
              </table>
            </td></tr>

            <!-- Divider -->
            <tr><td style='border-top:1px solid #E2E8F0;font-size:0;padding:0;'>&nbsp;</td></tr>

            <!-- Footer -->
            <tr><td style='padding:20px 0 0;text-align:center;'>
              <p style='margin:0;font-size:12px;color:#94A3B8;line-height:1.6;
                        font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                Acest email a fost trimis automat de <strong>{site_name}</strong>.<br>
                Daca nu doriti sa primiti astfel de notificari, contactati administratorul.
              </p>
            </td></tr>

          </table>
        </td>
      </tr>
    </table>
  </td></tr>
</table>
</body>
</html>"""
    return html_content


async def send_2fa_code_email(email: str, username: str, code: str, db=None) -> bool:
    """Trimite codul 2FA pe email.

    Optional `db` (AsyncSession): when provided, SMTP credentials are
    read from the encrypted secret_store via load_email_settings_with_db
    (CRIT-2 follow-up). When None, falls back to JSON + env-var SMTP_USER /
    SMTP_PASSWORD — keeps this function callable from non-DB contexts.
    """
    from sqlalchemy.ext.asyncio import AsyncSession as _AsyncSession
    if db is not None and isinstance(db, _AsyncSession):
        email_settings = await load_email_settings_with_db(db)
    else:
        email_settings = load_email_settings()

    if not email_settings.get("enabled", False):
        logger.warning("Email notifications disabled - cannot send 2FA code")
        return False

    smtp_host = email_settings.get("smtp_host", "")
    smtp_port = email_settings.get("smtp_port", 587)
    smtp_user = email_settings.get("smtp_user", "")
    smtp_password = email_settings.get("smtp_password", "")
    from_email = email_settings.get("smtp_from_email", smtp_user)
    site_name = get_site_name()
    from_name = email_settings.get("smtp_from_name", site_name)
    use_tls = email_settings.get("use_tls", True)
    use_ssl = email_settings.get("use_ssl", False)

    if not smtp_host or not smtp_user:
        logger.warning("SMTP not configured - cannot send 2FA code")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg['Subject'] = f"Cod de verificare - {site_name}"
        msg['From'] = f"{from_name} <{from_email}>"
        msg['To'] = email

        plain_text = f"Codul tau de verificare: {code}\nValid 5 minute."
        html_content = build_2fa_code_email_html(username, code, site_name)

        msg.attach(MIMEText(plain_text, "plain", "utf-8"))
        msg.attach(MIMEText(html_content, "html", "utf-8"))

        result = await asyncio.to_thread(
            _send_email_sync, smtp_host, smtp_port, smtp_user, smtp_password,
            from_email, from_name, email, use_tls, use_ssl, msg, email_settings.get("verify_ssl", True)
        )
        if result:
            logger.info(f"2FA code email sent to {email}")
        return result
    except Exception as e:
        logger.error(f"Error sending 2FA code to {email}: {e}")
        return False



async def send_temp_password_email(email: str, username: str, temp_password: str, db=None) -> bool:
    """Trimite parola temporara pe email.

    Optional `db` (AsyncSession): see send_2fa_code_email — same
    CRIT-2 secret_store path when provided.
    """
    from sqlalchemy.ext.asyncio import AsyncSession as _AsyncSession
    if db is not None and isinstance(db, _AsyncSession):
        email_settings = await load_email_settings_with_db(db)
    else:
        email_settings = load_email_settings()

    if not email_settings.get("enabled", False):
        logger.warning("Email notifications disabled - cannot send temp password")
        return False

    smtp_host = email_settings.get("smtp_host", "")
    smtp_port = email_settings.get("smtp_port", 587)
    smtp_user = email_settings.get("smtp_user", "")
    smtp_password = email_settings.get("smtp_password", "")
    from_email = email_settings.get("smtp_from_email", smtp_user)
    site_name = get_site_name()
    from_name = email_settings.get("smtp_from_name", site_name)
    use_tls = email_settings.get("use_tls", True)
    use_ssl = email_settings.get("use_ssl", False)

    if not smtp_host or not smtp_user:
        logger.warning("SMTP not configured - cannot send temp password")
        return False

    # F3 — escape user-controlled values before interpolation into HTML
    safe_site_name = html.escape(site_name)
    safe_username = html.escape(username)
    safe_temp_password = html.escape(temp_password)

    try:
        msg = MIMEMultipart("alternative")
        msg['Subject'] = f"Parola temporara - {safe_site_name}"
        msg['From'] = f"{from_name} <{from_email}>"
        msg['To'] = email

        plain_text = f"Salut {username},\n\nParola ta temporara: {temp_password}\n\nDupa autentificare vei fi rugat sa setezi o parola permanenta.\nParola permanenta expira in 90 de zile.\n\n{site_name}"

        color = "#667eea"
        bg = "#EFF6FF"
        gradient = "#667eea, #764ba2"

        html_content = f"""<!DOCTYPE html>
<html lang='ro' xmlns='http://www.w3.org/1999/xhtml'>
<head>
  <meta charset='UTF-8'>
  <meta name='viewport' content='width=device-width,initial-scale=1.0'>
  <meta http-equiv='X-UA-Compatible' content='IE=edge'>
  <meta name='color-scheme' content='light'>
  <meta name='supported-color-schemes' content='light'>
  <title>{safe_site_name}</title>
  <!--[if mso]><noscript><xml><o:OfficeDocumentSettings><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml></noscript><![endif]-->
</head>
<body style='margin:0;padding:0;background-color:#F1F5F9;color-scheme:light;' bgcolor='#F1F5F9'>
<table role='presentation' width='100%' cellpadding='0' cellspacing='0' style='background-color:#F1F5F9;'>
  <tr><td style='padding:32px 12px;' align='center'>
    <table role='presentation' width='100%' style='max-width:600px;' cellpadding='0' cellspacing='0'>

      <!-- Header -->
      <tr>
        <td bgcolor='#667eea' style='background-color:#667eea;background-image:linear-gradient(135deg,{gradient});padding:36px 32px 28px;text-align:center;
                   border-radius:16px 16px 0 0;'>
          <p style='font-size:44px;line-height:1;margin:0 0 12px;'>🔑</p>
          <h1 style='color:#ffffff;margin:0 0 4px;font-size:24px;font-weight:800;letter-spacing:-0.5px;
                     font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>{safe_site_name}</h1>
          <p style='color:rgba(255,255,255,0.88);margin:0;font-size:14px;font-weight:500;
                    font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
            Parola Temporara
          </p>
        </td>
      </tr>

      <!-- Body -->
      <tr>
        <td bgcolor='#ffffff' style='background-color:#ffffff;background:#ffffff;padding:32px;border-radius:0 0 16px 16px;
                   box-shadow:0 8px 32px rgba(0,0,0,0.10);'>
          <table role='presentation' width='100%' cellpadding='0' cellspacing='0'>

            <!-- Type badge -->
            <tr><td style='padding:0 0 20px;'>
              <span style='display:inline-block;padding:5px 14px;background:{bg};color:{color};
                           border:1px solid {color};border-radius:999px;
                           font-size:11px;font-weight:800;letter-spacing:0.8px;text-transform:uppercase;
                           font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                🔑 PAROLA TEMPORARA
              </span>
            </td></tr>

            <!-- Notification card -->
            <tr><td style='padding:0 0 24px;'>
              <table role='presentation' width='100%' cellpadding='0' cellspacing='0'
                     bgcolor='{bg}'
                     style='border:1px solid #E2E8F0;border-left:5px solid {color};
                            background:{bg};border-radius:0 12px 12px 0;'>
                <tr><td style='padding:20px 24px;'>
                  <p style='margin:0 0 8px;font-size:16px;color:#1E293B;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    Salut <strong>{safe_username}</strong>,
                  </p>
                  <p style='margin:0 0 20px;font-size:14px;color:#475569;line-height:1.7;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    Parola ta temporara este:
                  </p>
                  <table role='presentation' cellpadding='0' cellspacing='0' style='margin:0 auto;'>
                    <tr><td bgcolor='#F1F5F9' style='padding:16px 40px;background:#F1F5F9;border:2px dashed {color};border-radius:12px;text-align:center;'>
                      <span style='font-size:20px;font-weight:700;color:#1E293B;font-family:monospace;'>
                        {safe_temp_password}
                      </span>
                    </td></tr>
                  </table>
                </td></tr>
              </table>
            </td></tr>

            <!-- Info note -->
            <tr><td style='padding:0 0 24px;'>
              <table role='presentation' width='100%' cellpadding='0' cellspacing='0'
                     bgcolor='#FEF3C7'
                     style='background-color:#FEF3C7;background-image:linear-gradient(135deg,#FEF3C7,#FDE68A);border-left:4px solid #F59E0B;border-radius:0 8px 8px 0;'>
                <tr><td style='padding:16px 20px;'>
                  <p style='margin:0;font-size:13px;color:#B45309;line-height:1.5;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    ⚠️ Dupa autentificare vei fi rugat sa setezi o parola permanenta care expira in <strong>90 de zile</strong>.
                  </p>
                </td></tr>
              </table>
            </td></tr>

            <!-- Divider -->
            <tr><td style='border-top:1px solid #E2E8F0;font-size:0;padding:0;'>&nbsp;</td></tr>

            <!-- Footer -->
            <tr><td style='padding:20px 0 0;text-align:center;'>
              <p style='margin:0;font-size:12px;color:#94A3B8;line-height:1.6;
                        font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                Acest email a fost trimis automat de <strong>{site_name}</strong>.<br>
                Daca nu doriti sa primiti astfel de notificari, contactati administratorul.
              </p>
            </td></tr>

          </table>
        </td>
      </tr>
    </table>
  </td></tr>
</table>
</body>
</html>"""

        msg.attach(MIMEText(plain_text, "plain", "utf-8"))
        msg.attach(MIMEText(html_content, "html", "utf-8"))

        result = await asyncio.to_thread(
            _send_email_sync, smtp_host, smtp_port, smtp_user, smtp_password,
            from_email, from_name, email, use_tls, use_ssl, msg, email_settings.get("verify_ssl", True)
        )
        if result:
            logger.info(f"Temp password email sent to {email}")
        return result
    except Exception as e:
        logger.error(f"Error sending temp password to {email}: {e}")
        return False


async def send_password_reset_email(email: str, username: str, reset_token: str) -> bool:
    """
    Send password reset email with reset link.

    Args:
        email: Recipient email address
        username: User's username for personalization
        reset_token: Secure token for password reset

    Returns:
        True if sent successfully, False otherwise
    """
    settings = load_email_settings()

    if not settings.get("enabled", False):
        logger.warning("Email notifications are disabled - cannot send password reset email")
        return False

    smtp_host = settings.get("smtp_host", "")
    smtp_port = settings.get("smtp_port", 587)
    smtp_user = settings.get("smtp_user", "")
    smtp_password = settings.get("smtp_password", "")
    from_email = settings.get("smtp_from_email", smtp_user)
    site_name = get_site_name()
    from_name = settings.get("smtp_from_name", site_name)
    use_tls = settings.get("use_tls", True)
    use_ssl = settings.get("use_ssl", False)

    if not smtp_host or not smtp_user:
        logger.warning("SMTP not fully configured - cannot send password reset email")
        return False

    # Build reset link
    frontend_url = get_frontend_url()
    reset_link = f"{frontend_url}/reset-password/{reset_token}"

    try:
        # Create email message
        msg = MIMEMultipart("alternative")
        msg['Subject'] = "Resetare Parola - {{ORG_NAME}}"
        msg['From'] = f"{from_name} <{from_email}>"
        msg['To'] = email

        # Plain text version
        plain_text = f"""Resetare Parola - {site_name}

Salut {username},

Am primit o solicitare de resetare a parolei pentru contul tau.

Pentru a reseta parola, acceseaza urmatorul link:
{reset_link}

Acest link este valid 1 ora de la primirea acestui email.

Daca nu ai solicitat resetarea parolei, te rugam sa ignori acest email.

---
{site_name} - {{ORG_NAME}}
Acest email a fost trimis automat."""

        # HTML version
        html_content = build_password_reset_email_html(username, reset_link, site_name)

        msg.attach(MIMEText(plain_text, "plain", "utf-8"))
        msg.attach(MIMEText(html_content, "html", "utf-8"))

        # Send email in separate thread to avoid blocking
        result = await asyncio.to_thread(
            _send_email_sync, smtp_host, smtp_port, smtp_user, smtp_password,
            from_email, from_name, email, use_tls, use_ssl, msg, settings.get("verify_ssl", True)
        )

        if result:
            logger.info(f"Password reset email sent successfully to {email}")
        else:
            logger.error(f"Failed to send password reset email to {email}")

        return result

    except Exception as e:
        logger.error(f"Error sending password reset email to {email}: {e}")
        return False


async def send_vendor_password_email(to_email: str, username: str, new_password: str, db=None) -> bool:
    """Send a vendor their newly-reset password by email (CRIT-4).

    Used by /api/vendors/{id}/reset-password — the password is NEVER
    returned in the HTTP response. XSS-escapes username and password
    in the HTML body (F3 mitigation).

    Optional `db` (AsyncSession): see send_2fa_code_email — same
    CRIT-2 secret_store path when provided.
    """
    import html
    from sqlalchemy.ext.asyncio import AsyncSession as _AsyncSession
    if db is not None and isinstance(db, _AsyncSession):
        settings = await load_email_settings_with_db(db)
    else:
        settings = load_email_settings()

    if not settings.get("enabled", False):
        logger.warning("Email notifications are disabled — vendor password cannot be emailed")
        return False

    smtp_host = settings.get("smtp_host", "")
    smtp_port = settings.get("smtp_port", 587)
    smtp_user = settings.get("smtp_user", "")
    smtp_password = settings.get("smtp_password", "")
    from_email = settings.get("smtp_from_email", smtp_user)
    site_name = get_site_name()
    from_name = settings.get("smtp_from_name", site_name)
    use_tls = settings.get("use_tls", True)
    use_ssl = settings.get("use_ssl", False)

    if not smtp_host or not smtp_user:
        logger.warning("SMTP not configured — cannot send vendor password email")
        return False

    safe_username = html.escape(username)
    safe_password = html.escape(new_password)

    try:
        msg = MIMEMultipart("alternative")
        msg['Subject'] = "Parola ta a fost resetata"
        msg['From'] = f"{from_name} <{from_email}>"
        msg['To'] = to_email

        plain_text = (
            f"Salut {username},\n\n"
            f"Parola ta a fost resetata de catre un administrator.\n\n"
            f"Username: {username}\n"
            f"Noua parola: {new_password}\n\n"
            f"Te rugam sa te autentifici si sa schimbi parola la prima conectare."
        )

        # Premium HTML template (matches send_temp_password_email / send_2fa_code_email).
        # XSS-safe: safe_username + safe_password are html.escape()'d above.
        color = "#667eea"
        bg = "#EFF6FF"
        gradient = "#667eea, #764ba2"

        html_body = f"""<!DOCTYPE html>
<html lang='ro' xmlns='http://www.w3.org/1999/xhtml'>
<head>
  <meta charset='UTF-8'>
  <meta name='viewport' content='width=device-width,initial-scale=1.0'>
  <meta http-equiv='X-UA-Compatible' content='IE=edge'>
  <meta name='color-scheme' content='light'>
  <meta name='supported-color-schemes' content='light'>
  <title>{site_name}</title>
  <!--[if mso]><noscript><xml><o:OfficeDocumentSettings><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml></noscript><![endif]-->
</head>
<body style='margin:0;padding:0;background-color:#F1F5F9;color-scheme:light;' bgcolor='#F1F5F9'>
<table role='presentation' width='100%' cellpadding='0' cellspacing='0' style='background-color:#F1F5F9;'>
  <tr><td style='padding:32px 12px;' align='center'>
    <table role='presentation' width='100%' style='max-width:600px;' cellpadding='0' cellspacing='0'>

      <!-- Header -->
      <tr>
        <td bgcolor='#667eea' style='background-color:#667eea;background-image:linear-gradient(135deg,{gradient});padding:36px 32px 28px;text-align:center;
                   border-radius:16px 16px 0 0;'>
          <p style='font-size:44px;line-height:1;margin:0 0 12px;'>🔑</p>
          <h1 style='color:#ffffff;margin:0 0 4px;font-size:24px;font-weight:800;letter-spacing:-0.5px;
                     font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>{site_name}</h1>
          <p style='color:rgba(255,255,255,0.88);margin:0;font-size:14px;font-weight:500;
                    font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
            Parola Resetata
          </p>
        </td>
      </tr>

      <!-- Body -->
      <tr>
        <td bgcolor='#ffffff' style='background-color:#ffffff;background:#ffffff;padding:32px;border-radius:0 0 16px 16px;
                   box-shadow:0 8px 32px rgba(0,0,0,0.10);'>
          <table role='presentation' width='100%' cellpadding='0' cellspacing='0'>

            <!-- Type badge -->
            <tr><td style='padding:0 0 20px;'>
              <span style='display:inline-block;padding:5px 14px;background:{bg};color:{color};
                           border:1px solid {color};border-radius:999px;
                           font-size:11px;font-weight:800;letter-spacing:0.8px;text-transform:uppercase;
                           font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                🔑 PAROLA RESETATA
              </span>
            </td></tr>

            <!-- Notification card -->
            <tr><td style='padding:0 0 24px;'>
              <table role='presentation' width='100%' cellpadding='0' cellspacing='0'
                     bgcolor='{bg}'
                     style='border:1px solid #E2E8F0;border-left:5px solid {color};
                            background:{bg};border-radius:0 12px 12px 0;'>
                <tr><td style='padding:20px 24px;'>
                  <p style='margin:0 0 8px;font-size:16px;color:#1E293B;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    Salut <strong>{safe_username}</strong>,
                  </p>
                  <p style='margin:0 0 16px;font-size:14px;color:#475569;line-height:1.7;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    Parola ta a fost resetata de catre un administrator. Foloseste credentialele de mai jos pentru a te autentifica:
                  </p>
                  <table role='presentation' width='100%' cellpadding='0' cellspacing='0'
                         style='margin:0 0 14px;'>
                    <tr><td bgcolor='#F1F5F9' style='padding:12px 18px;background:#F1F5F9;border:2px dashed {color};border-radius:12px;'>
                      <p style='margin:0 0 6px;font-size:12px;color:#64748B;font-weight:700;letter-spacing:0.4px;text-transform:uppercase;
                                font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>Utilizator</p>
                      <p style='margin:0 0 12px;font-size:16px;font-weight:700;color:#1E293B;font-family:monospace;'>{safe_username}</p>
                      <p style='margin:0 0 6px;font-size:12px;color:#64748B;font-weight:700;letter-spacing:0.4px;text-transform:uppercase;
                                font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>Parola noua</p>
                      <p style='margin:0;font-size:16px;font-weight:700;color:#1E293B;font-family:monospace;word-break:break-all;'>{safe_password}</p>
                    </td></tr>
                  </table>
                </td></tr>
              </table>
            </td></tr>

            <!-- Info note -->
            <tr><td style='padding:0 0 24px;'>
              <table role='presentation' width='100%' cellpadding='0' cellspacing='0'
                     bgcolor='#FEF3C7'
                     style='background-color:#FEF3C7;background-image:linear-gradient(135deg,#FEF3C7,#FDE68A);border-left:4px solid #F59E0B;border-radius:0 8px 8px 0;'>
                <tr><td style='padding:16px 20px;'>
                  <p style='margin:0;font-size:13px;color:#B45309;line-height:1.5;
                            font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                    ⚠️ Te rugam sa te autentifici cat mai curand si sa schimbi parola la prima conectare.
                  </p>
                </td></tr>
              </table>
            </td></tr>

            <!-- Divider -->
            <tr><td style='border-top:1px solid #E2E8F0;font-size:0;padding:0;'>&nbsp;</td></tr>

            <!-- Footer -->
            <tr><td style='padding:20px 0 0;text-align:center;'>
              <p style='margin:0;font-size:12px;color:#94A3B8;line-height:1.6;
                        font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;'>
                Acest email a fost trimis automat de <strong>{site_name}</strong>.<br>
                Daca nu ai solicitat resetarea, contactati administratorul imediat.
              </p>
            </td></tr>

          </table>
        </td>
      </tr>
    </table>
  </td></tr>
</table>
</body>
</html>"""

        msg.attach(MIMEText(plain_text, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        result = await asyncio.to_thread(
            _send_email_sync, smtp_host, smtp_port, smtp_user, smtp_password,
            from_email, from_name, to_email, use_tls, use_ssl, msg,
            settings.get("verify_ssl", True),
        )
        if result:
            logger.info(f"Vendor password email sent to {to_email}")
        else:
            logger.error(f"Failed to send vendor password email to {to_email}")
        return result

    except Exception as e:
        logger.error(f"Error sending vendor password email to {to_email}: {e}")
        return False
