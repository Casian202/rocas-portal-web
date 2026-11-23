# Backend Map — Portal-web (cartografiere backend)

- Generat: 2026-11-23 (A.R.I.S., sub-agent backend-map; sursă: `/home/user/Portal-web`, branch `master`, HEAD `3c025fe 2026-11-18 12:01:13 +0200 feat(aquakeys): digest HTML frumos + doar persoanele sub prag in [TEST]`)
- Repo STRICT read-only: nu s-a rulat serverul, nu s-a instalat nimic; toate cifrele sunt rezultatul comenzilor read-only (find/grep/wc) — 100% KNOWN, altfel marcate KNOWN/INFERRED/UNKNOWN.

## 1. Stivă

| Componentă | Valoare | Sursă |
|---|---|---|
| Framework | **FastAPI 0.115.0**, Pydantic 2.9.2, pydantic-settings 2.6.0 | backend/requirements.txt:1-3 |
| Server | **uvicorn[standard] 0.32.0** — CMD uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1 --ws auto | backend/Dockerfile:33 |
| Entry point Python | `app = FastAPI(` la **backend/main.py:171** (monolit **26.979 linii**); `if __name__ == "__main__"` la backend/main.py:26976 | grep entrypoint |
| DB | PostgreSQL: SQLAlchemy 2.0.36 **async** (create_async_engine), asyncpg 0.30 / psycopg2-binary 2.9.10; alembic 1.14.0 listat, DAR fără versions (0 fișiere .py în migrations/) | requirements.txt:4-7; backend/database.py:1-15; ls migrations |
| Queue/scheduler | Celery 5.4.0 + redis 5.2.0 + kombu + flower (backend/worker.py, 224 ln; servicii compose celery-worker, flower) | requirements.txt; docker-compose.yml:281-317 |
| Storage/extra DB | Elasticsearch 8.16.0, MongoDB (motor 3.6.0, itsm_logs), Redis cache | requirements.txt; docker-compose.yml:224-226 |
| Auth | python-jose (JWT), passlib+bcrypt, MSAL 1.31 + azure-identity 1.19 (Azure AD) | requirements.txt |
| Documente | pypdf, python-docx, mammoth, reportlab, pdf2docx, openpyxl, dbfread, docxtpl, lxml, Pillow, PyMuPDF (AGPL — DOAR analyzer/verify caiet v3) | requirements.txt:30-47 |
| Observabilitate | sentry-sdk[fastapi] 2.19.2 | requirements.txt:49 |
| Containere | backend: python:3.11-slim, ENTRYPOINT `/entrypoint.sh` (rulează migrările SQL prin psql cu tabel de tracking), volumes `./backend:/app` | backend/Dockerfile:2,32; backend/entrypoint.sh:1-32; docker-compose.yml:201-260 |
| Middleware | add_middleware la ['main.py:212', 'main.py:215', 'main.py:311', 'main.py:314', 'main.py:391']; CORS la ['main.py:2', 'main.py:216']; include_router la [178, 18578]; lifespan/on_event: ['main.py:895: @app.on_event("startup")', 'main.py:1048: @app.on_event("shutdown")', 'main.py:12699: vendor_notification_event = {'] | grep main.py |
| Sentry | init la main.py:152 | grep main.py |

## 2. Rute (API HTTP + WebSocket)

- total rute reale: **546** = 542 rute standard `@app.(get|post|put|delete|patch|websocket)("...")` în backend/main.py + 1 `@app.api_route(...)` tot în backend/main.py (main.py:21298, POST+PATCH) + 3 `@app.websocket` în backend/websocket_routes.py. Verificare arbitrară: 550 decoratori `@app.`/`@router.` − 546 rute = **4 decoratori non-rută** (2 exception_handler, 2 on_event) — enumerați mai jos.

### 2.1 Distribuție pe metodă

| Metodă | Nr |
|---|---|
| GET | 242 |
| POST | 204 |
| PUT | 48 |
| DELETE | 33 |
| PATCH | 14 |
| POST+PATCH (`@app.api_route` ×1, main.py:21298) | 1 |
| WEBSOCKET | 4 |
| **TOTAL** | **546** |

Decoratori non-rută (excluși din total): 
```
main.py:181: @app.exception_handler(RequestValidationError)
main.py:198: @app.exception_handler(Exception)
main.py:895: @app.on_event("startup")
main.py:1048: @app.on_event("shutdown")
```

### 2.2 Tabel grupat — METHOD | PATH | handler(file:line)

**Sistem / Health — 2 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/health | main.py:1066 → `health_check:1067` |
| GET | /api/health/detailed | main.py:1529 → `detailed_health_check:1530` |

**Admin — 76 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/admin/agents/{agent_id}/claimed-tickets | main.py:7886 → `get_agent_claimed_tickets:7887` |
| POST | /api/admin/application-access | main.py:8152 → `set_application_user_access:8153` |
| GET | /api/admin/application-access/{app_id} | main.py:8126 → `get_application_user_access:8127` |
| DELETE | /api/admin/application-access/{app_id}/{user_id} | main.py:8227 → `remove_application_user_access:8228` |
| GET | /api/admin/application-agents | main.py:7796 → `get_application_agents:7797` |
| POST | /api/admin/application-agents | main.py:7938 → `create_application_agent:7939` |
| POST | /api/admin/application-agents/bulk | main.py:7987 → `create_application_agents_bulk:7988` |
| GET | /api/admin/application-agents/by-application/{app_id} | main.py:8096 → `get_agents_by_application:8097` |
| DELETE | /api/admin/application-agents/user/{user_id} | main.py:8061 → `delete_agent_completely:8062` |
| DELETE | /api/admin/application-agents/{agent_id} | main.py:8025 → `remove_application_agent:8026` |
| POST | /api/admin/bootstrap-users/disable | main.py:1628 → `disable_bootstrap_users:1629` |
| DELETE | /api/admin/bootstrap-users/disable | main.py:1657 → `enable_bootstrap_users:1658` |
| GET | /api/admin/bootstrap-users/status | main.py:1593 → `get_bootstrap_status:1594` |
| PUT | /api/admin/canvas/config | main.py:15435 → `update_canvas_config:15436` |
| PUT | /api/admin/canvas/projects/{project_id}/template | main.py:15641 → `set_canvas_template:15642` |
| GET | /api/admin/canvas/templates | main.py:15660 → `admin_list_templates:15661` |
| POST | /api/admin/canvas/templates | main.py:15672 → `admin_create_template:15673` |
| DELETE | /api/admin/canvas/templates/{project_id} | main.py:15699 → `admin_delete_template:15700` |
| GET | /api/admin/email-settings | main.py:6357 → `get_email_settings:6358` |
| POST | /api/admin/email-settings | main.py:6370 → `update_email_settings:6371` |
| POST | /api/admin/email-settings/test | main.py:6450 → `test_email_connection:6451` |
| POST | /api/admin/email-settings/test-send | main.py:6460 → `test_send_email:6461` |
| GET | /api/admin/email-settings/users | main.py:6481 → `get_all_users_for_email:6482` |
| POST | /api/admin/entra-sync-users | main.py:3596 → `admin_entra_sync_users:3597` |
| POST | /api/admin/process-access | main.py:14991 → `set_process_user_access:14992` |
| GET | /api/admin/process-access/{process_id} | main.py:14980 → `get_process_user_access:14981` |
| DELETE | /api/admin/process-access/{process_id}/{user_id} | main.py:15002 → `remove_process_user_access:15003` |
| POST | /api/admin/reinitialize-db | main.py:1559 → `reinitialize_database:1560` |
| GET | /api/admin/retention/expired | main.py:3824 → `list_expired_rows:3825` |
| POST | /api/admin/retention/mark-now | main.py:3882 → `trigger_mark_expired:3883` |
| POST | /api/admin/retention/purge | main.py:3855 → `purge_expired_rows:3856` |
| GET | /api/admin/scada/backup | main.py:24408 → `admin_get_backup_settings:24409` |
| PATCH | /api/admin/scada/backup | main.py:24420 → `admin_patch_backup_settings:24421` |
| POST | /api/admin/scada/backup/test | main.py:24463 → `admin_test_backup_connection:24464` |
| GET | /api/admin/scada/minutes-template | main.py:23573 → `scada_minutes_template_get:23574` |
| PUT | /api/admin/scada/minutes-template | main.py:23608 → `scada_minutes_template_put:23609` |
| DELETE | /api/admin/scada/minutes-template | main.py:23663 → `scada_minutes_template_delete:23664` |
| GET | /api/admin/scada/module-logo | main.py:23733 → `scada_module_logo_get:23734` |
| PUT | /api/admin/scada/module-logo | main.py:23771 → `scada_module_logo_put:23772` |
| DELETE | /api/admin/scada/module-logo | main.py:23817 → `scada_module_logo_delete:23818` |
| PATCH | /api/admin/scada/settings | main.py:23532 → `scada_patch_settings:23533` |
| GET | /api/admin/settings | main.py:6590 → `get_admin_settings:6591` |
| POST | /api/admin/settings | main.py:6597 → `save_admin_settings:6598` |
| GET | /api/admin/super-admins | main.py:8527 → `get_super_admins:8528` |
| GET | /api/admin/themes | main.py:6767 → `list_themes:6768` |
| POST | /api/admin/themes | main.py:6787 → `create_theme:6788` |
| GET | /api/admin/themes/{theme_id} | main.py:6778 → `get_theme:6779` |
| PUT | /api/admin/themes/{theme_id} | main.py:6809 → `update_theme:6810` |
| DELETE | /api/admin/themes/{theme_id} | main.py:6827 → `archive_theme:6828` |
| POST | /api/admin/themes/{theme_id}/clone | main.py:6837 → `clone_theme:6838` |
| DELETE | /api/admin/themes/{theme_id}/permanent | main.py:6867 → `hard_delete_theme:6868` |
| POST | /api/admin/themes/{theme_id}/restore | main.py:6857 → `restore_theme:6858` |
| POST | /api/admin/upload-background | main.py:6667 → `upload_background_image:6668` |
| GET | /api/admin/users | main.py:6911 → `get_admin_users:6912` |
| POST | /api/admin/users | main.py:6929 → `create_admin_user:6930` |
| POST | /api/admin/users/acknowledge-password | main.py:7303 → `acknowledge_password:7304` |
| GET | /api/admin/users/check-password/{email} | main.py:7227 → `check_password_expiry:7228` |
| DELETE | /api/admin/users/{user_id} | main.py:6971 → `delete_admin_user:6972` |
| PUT | /api/admin/users/{user_id} | main.py:7013 → `update_admin_user:7014` |
| POST | /api/admin/users/{user_id}/grant-super-admin | main.py:8405 → `grant_super_admin:8406` |
| POST | /api/admin/users/{user_id}/revoke-super-admin | main.py:8469 → `revoke_super_admin:8470` |
| PUT | /api/admin/users/{user_id}/suspend | main.py:6996 → `suspend_admin_user:6997` |
| PUT | /api/admin/users/{user_id}/toggle-2fa | main.py:6979 → `toggle_admin_user_2fa:6980` |
| GET | /api/admin/video-call/calls | main.py:9785 → `get_all_calls_admin:9786` |
| DELETE | /api/admin/video-call/calls/{call_id} | main.py:10299 → `delete_call_admin:10300` |
| GET | /api/admin/video-call/participants | main.py:9756 → `get_video_call_participants:9757` |
| GET | /api/admin/video-call/settings | main.py:9142 → `get_video_call_settings:9143` |
| PUT | /api/admin/video-call/settings | main.py:9170 → `update_video_call_settings:9171` |
| GET | /api/admin/video-call/stats | main.py:9929 → `get_video_call_stats:9930` |
| GET | /api/admin/video/call-export | main.py:10126 → `admin_video_call_export:10127` |
| GET | /api/admin/video/recordings | main.py:24317 → `admin_list_recordings:24318` |
| POST | /api/admin/video/recordings/{session_id}/reminutes | main.py:24357 → `admin_reminutes:24358` |
| POST | /api/admin/video/recordings/{session_id}/retranscribe | main.py:24199 → `admin_retranscribe:24200` |
| GET | /api/admin/video/settings/transcribe | main.py:24090 → `admin_get_transcribe_settings:24091` |
| PATCH | /api/admin/video/settings/transcribe | main.py:24103 → `admin_patch_transcribe_settings:24104` |
| POST | /api/admin/video/settings/transcribe/test | main.py:24143 → `admin_test_transcribe:24144` |

**Autentificare (auth + 2FA) — 15 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/auth/admin-login | main.py:3632 → `admin_login:3633` |
| POST | /api/auth/admin-login-v2 | main.py:7326 → `admin_login_v2:7327` |
| POST | /api/auth/admin-request-reset | main.py:7493 → `admin_request_reset:7494` |
| POST | /api/auth/admin-set-password | main.py:7463 → `admin_set_password:7464` |
| POST | /api/auth/entra-login | main.py:3541 → `entra_login:3542` |
| POST | /api/auth/login | main.py:3516 → `login:3517` |
| POST | /api/auth/password-reset/complete | main.py:7670 → `complete_password_reset:7671` |
| POST | /api/auth/password-reset/request | main.py:7535 → `request_password_reset:7536` |
| GET | /api/auth/password-reset/verify/{token} | main.py:7612 → `verify_password_reset_token:7613` |
| POST | /api/auth/register | main.py:3895 → `register:3896` |
| POST | /api/auth/resend-2fa | main.py:7433 → `resend_2fa_code:7434` |
| POST | /api/auth/vendor-login | main.py:11981 → `vendor_login:11982` |
| POST | /api/auth/vendor-request-reset | main.py:12001 → `vendor_request_reset:12002` |
| POST | /api/auth/vendor-resend-2fa | main.py:11886 → `vendor_resend_2fa:11887` |
| POST | /api/auth/vendor-set-password | main.py:11991 → `vendor_set_password:11992` |

**Utilizatori — 16 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/users | main.py:3908 → `get_all_users:3909` |
| POST | /api/users/accept-gdpr | main.py:3713 → `accept_gdpr:3714` |
| POST | /api/users/activity/ticket | main.py:4080 → `update_ticket_activity:4081` |
| GET | /api/users/agents | main.py:4062 → `get_all_agents:4063` |
| GET | /api/users/agents/skill/{skill} | main.py:4069 → `get_agents_by_skill_duplicate:4070` |
| GET | /api/users/by-email/{email:path} | main.py:4020 → `get_user_by_email:4021` |
| POST | /api/users/change-password | main.py:4271 → `change_password:4272` |
| GET | /api/users/departments | main.py:3955 → `get_user_departments:3956` |
| POST | /api/users/heartbeat | main.py:4171 → `user_heartbeat:4172` |
| DELETE | /api/users/me | main.py:3782 → `request_self_account_deletion:3783` |
| GET | /api/users/me/data-export | main.py:3750 → `export_my_data:3751` |
| GET | /api/users/with-details | main.py:3931 → `get_all_users_with_details:3932` |
| GET | /api/users/{user_id} | main.py:3973 → `get_user_profile:3974` |
| PUT | /api/users/{user_id} | main.py:7085 → `update_db_user:7086` |
| DELETE | /api/users/{user_id} | main.py:7150 → `delete_db_user:7151` |
| PUT | /api/users/{user_id}/profile | main.py:4254 → `update_user_profile:4255` |

**AI — AquaAI Assistant — 22 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/ai/app-configs | main.py:10561 → `get_ai_app_configs:10562` |
| PUT | /api/ai/app-configs/{application_id} | main.py:10567 → `update_ai_app_config:10568` |
| POST | /api/ai/chat | main.py:10573 → `ai_chat:10574` |
| POST | /api/ai/chat/stream/{user_email} | main.py:10601 → `ai_chat_stream:10602` |
| POST | /api/ai/chat/{user_email} | main.py:10588 → `ai_chat_as_user:10589` |
| POST | /api/ai/convert-documents/{application_id} | main.py:10712 → `convert_ai_documents:10713` |
| POST | /api/ai/convert-module-documents/{application_id} | main.py:10728 → `convert_ai_module_documents:10729` |
| POST | /api/ai/create-ticket/{user_email} | main.py:10636 → `ai_create_ticket:10637` |
| GET | /api/ai/document-status/{application_id} | main.py:10769 → `get_ai_document_status:10770` |
| POST | /api/ai/documents/{application_id}/attach | main.py:10739 → `ai_attach_document:10740` |
| POST | /api/ai/documents/{application_id}/detach | main.py:10755 → `ai_detach_document:10756` |
| GET | /api/ai/enabled-apps | main.py:10698 → `get_ai_enabled_apps:10699` |
| GET | /api/ai/models | main.py:10686 → `get_ai_models:10687` |
| POST | /api/ai/quota/extend/{user_email} | main.py:10817 → `extend_ai_quota:10818` |
| GET | /api/ai/quota/{user_email} | main.py:10810 → `get_ai_quota:10811` |
| GET | /api/ai/session/{session_id} | main.py:10671 → `get_ai_session:10672` |
| POST | /api/ai/session/{session_id}/close | main.py:10680 → `close_ai_session:10681` |
| GET | /api/ai/settings | main.py:10520 → `get_ai_settings:10521` |
| PUT | /api/ai/settings | main.py:10541 → `update_ai_settings:10542` |
| GET | /api/ai/settings/public | main.py:10529 → `get_ai_settings_public:10530` |
| GET | /api/ai/status | main.py:10802 → `get_ai_status:10803` |
| GET | /api/ai/test-connection | main.py:10692 → `test_ai_connection:10693` |

**SCADA (dispecerizare Centru) — 86 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST+PATCH | /api/scada/assignments | main.py:21298 → `scada_set_assignment:21299` |
| GET | /api/scada/admin/profiles/{profile_id}/grants | main.py:21204 → `scada_grants_get:21205` |
| PUT | /api/scada/admin/profiles/{profile_id}/grants | main.py:21228 → `scada_grants_put:21229` |
| GET | /api/scada/assignments | main.py:21272 → `scada_list_assignments:21273` |
| GET | /api/scada/calls | main.py:24220 → `scada_list_calls:24221` |
| POST | /api/scada/calls/direct | main.py:25604 → `scada_start_direct_call:25605` |
| GET | /api/scada/calls/history | main.py:25054 → `scada_calls_history:25055` |
| GET | /api/scada/calls/{session_id}/files/{kind} | main.py:24269 → `scada_call_file_get:24270` |
| POST | /api/scada/calls/{session_id}/minutes/draft | main.py:24740 → `scada_minutes_draft:24741` |
| GET | /api/scada/calls/{session_id}/minutes/draft | main.py:24762 → `scada_minutes_draft_get:24763` |
| POST | /api/scada/calls/{session_id}/minutes/finalize | main.py:24778 → `scada_minutes_finalize:24779` |
| POST | /api/scada/calls/{session_id}/recording/chunk | main.py:23975 → `scada_recording_chunk:23976` |
| POST | /api/scada/calls/{session_id}/recording/complete | main.py:24002 → `scada_recording_complete:24003` |
| POST | /api/scada/calls/{session_id}/recording/init | main.py:23931 → `scada_recording_init:23932` |
| POST | /api/scada/calls/{session_id}/speaker-ticks | main.py:24034 → `scada_speaker_ticks:24035` |
| GET | /api/scada/export | main.py:25079 → `scada_export_excel:25080` |
| GET | /api/scada/kpi/agents | main.py:24982 → `scada_kpi_agents:24983` |
| GET | /api/scada/kpi/targets/{profile_id} | main.py:25014 → `scada_kpi_target_get:25015` |
| PUT | /api/scada/kpi/targets/{profile_id} | main.py:25036 → `scada_kpi_target_put:25037` |
| GET | /api/scada/locations | main.py:20978 → `scada_list_locations:20979` |
| POST | /api/scada/locations | main.py:20990 → `scada_create_location:20991` |
| PATCH | /api/scada/locations/{loc_id} | main.py:21004 → `scada_patch_location:21005` |
| GET | /api/scada/me | main.py:21326 → `scada_me:21327` |
| GET | /api/scada/profiles | main.py:21022 → `scada_list_profiles:21023` |
| POST | /api/scada/profiles | main.py:21045 → `scada_create_profile:21046` |
| GET | /api/scada/profiles/{profile_id} | main.py:21034 → `scada_profile_detail:21035` |
| PATCH | /api/scada/profiles/{profile_id} | main.py:21058 → `scada_patch_profile:21059` |
| DELETE | /api/scada/profiles/{profile_id} | main.py:21171 → `scada_delete_profile:21172` |
| PATCH | /api/scada/profiles/{profile_id}/activate | main.py:21136 → `scada_activate_profile:21137` |
| PATCH | /api/scada/profiles/{profile_id}/deactivate | main.py:21122 → `scada_deactivate_profile:21123` |
| POST | /api/scada/profiles/{profile_id}/handover | main.py:21107 → `scada_handover:21108` |
| PATCH | /api/scada/profiles/{profile_id}/level | main.py:21155 → `scada_patch_profile_level:21156` |
| PATCH | /api/scada/profiles/{profile_id}/location | main.py:21074 → `scada_assign_profile_location:21075` |
| PATCH | /api/scada/profiles/{profile_id}/recording-override | main.py:21090 → `scada_set_recording_override:21091` |
| GET | /api/scada/quick-dial | main.py:25556 → `scada_quick_dial:25557` |
| POST | /api/scada/tickets | main.py:22859 → `scada_create_ticket:22860` |
| GET | /api/scada/tickets | main.py:22875 → `scada_list_tickets:22876` |
| GET | /api/scada/tickets/{ticket_id} | main.py:22973 → `scada_get_ticket:22974` |
| PATCH | /api/scada/tickets/{ticket_id} | main.py:23219 → `scada_patch_ticket:23220` |
| POST | /api/scada/tickets/{ticket_id}/acknowledge | main.py:23236 → `scada_acknowledge_ticket:23237` |
| POST | /api/scada/tickets/{ticket_id}/attachments | main.py:25736 → `scada_ticket_upload_attachment:25737` |
| GET | /api/scada/tickets/{ticket_id}/attachments | main.py:25795 → `scada_ticket_list_attachments:25796` |
| GET | /api/scada/tickets/{ticket_id}/attachments/{att_id}/download | main.py:25821 → `scada_ticket_attachment_download:25822` |
| POST | /api/scada/tickets/{ticket_id}/call | main.py:25358 → `scada_ticket_start_call:25359` |
| GET | /api/scada/tickets/{ticket_id}/cc | main.py:23072 → `scada_ticket_cc_list:23073` |
| POST | /api/scada/tickets/{ticket_id}/cc | main.py:23105 → `scada_ticket_cc_add:23106` |
| DELETE | /api/scada/tickets/{ticket_id}/cc | main.py:23170 → `scada_ticket_cc_remove:23171` |
| GET | /api/scada/tickets/{ticket_id}/chat/export-pdf | main.py:23509 → `scada_chat_pdf_export:23510` |
| POST | /api/scada/tickets/{ticket_id}/close | main.py:23404 → `scada_close_ticket:23405` |
| POST | /api/scada/tickets/{ticket_id}/close-approve | main.py:23444 → `scada_close_approve:23445` |
| POST | /api/scada/tickets/{ticket_id}/close-decline | main.py:23462 → `scada_close_decline:23463` |
| POST | /api/scada/tickets/{ticket_id}/close-request | main.py:23422 → `scada_close_request:23423` |
| POST | /api/scada/tickets/{ticket_id}/comments | main.py:23480 → `scada_add_comment:23481` |
| GET | /api/scada/tickets/{ticket_id}/comments | main.py:23497 → `scada_list_comments:23498` |
| POST | /api/scada/tickets/{ticket_id}/delegate-vendor | main.py:21399 → `scada_delegate_vendor:21400` |
| GET | /api/scada/tickets/{ticket_id}/download-attachments | main.py:26200 → `scada_download_all_attachments:26201` |
| GET | /api/scada/tickets/{ticket_id}/export-pdf | main.py:26089 → `scada_ticket_export_pdf:26090` |
| GET | /api/scada/tickets/{ticket_id}/history | main.py:23006 → `scada_ticket_history:23007` |
| GET | /api/scada/tickets/{ticket_id}/read-status | main.py:23029 → `scada_ticket_read_status:23030` |
| POST | /api/scada/tickets/{ticket_id}/reopen-outcome | main.py:23363 → `scada_reopen_outcome:23364` |
| POST | /api/scada/tickets/{ticket_id}/reopen-request | main.py:23348 → `scada_reopen_request:23349` |
| POST | /api/scada/tickets/{ticket_id}/transfer | main.py:23253 → `scada_transfer_ticket:23254` |
| POST | /api/scada/tickets/{ticket_id}/transfer-accept | main.py:23317 → `scada_transfer_accept:23318` |
| POST | /api/scada/tickets/{ticket_id}/transfer-decline | main.py:23331 → `scada_transfer_decline:23332` |
| POST | /api/scada/tickets/{ticket_id}/transfer-request | main.py:23299 → `scada_transfer_request:23300` |
| POST | /api/scada/tickets/{ticket_id}/waiver | main.py:23379 → `scada_ticket_waiver:23380` |
| GET | /api/scada/transfer-targets | main.py:23271 → `scada_transfer_targets:23272` |
| GET | /api/scada/tutorial | main.py:25235 → `scada_tutorial_get:25236` |
| PUT | /api/scada/tutorial/videos | main.py:25251 → `scada_tutorial_put_videos:25252` |
| GET | /api/scada/users-without-profile | main.py:21314 → `scada_users_without_profile:21315` |
| GET | /api/scada/vendor-delegations | main.py:21661 → `scada_list_vendor_delegations:21662` |
| GET | /api/scada/vendor-delegations/{vendor_ticket_id}/chat-history.pdf | main.py:26063 → `scada_delegation_chat_history_download:26064` |
| PATCH | /api/scada/vendor-delegations/{vendor_ticket_id}/docs | main.py:25897 → `scada_delegation_docs_visibility:25898` |
| GET | /api/scada/vendor-delegations/{vendor_ticket_id}/docs | main.py:26024 → `scada_delegation_docs_list:26025` |
| GET | /api/scada/vendor-delegations/{vendor_ticket_id}/docs/{att_id}/download | main.py:26042 → `scada_delegation_doc_download:26043` |
| GET | /api/scada/vendor-delegations/{vt_id} | main.py:21628 → `scada_vendor_delegation_detail:21629` |
| GET | /api/scada/vendor-delegations/{vt_id}/deviz | main.py:21784 → `scada_deviz_blob:21785` |
| POST | /api/scada/vendor-delegations/{vt_id}/deviz/accept | main.py:21992 → `scada_deviz_accept:21993` |
| POST | /api/scada/vendor-delegations/{vt_id}/deviz/refuse | main.py:22004 → `scada_deviz_refuse:22005` |
| GET | /api/scada/vendor-delegations/{vt_id}/deviz/status | main.py:21810 → `scada_deviz_status:21811` |
| GET | /api/scada/vendor-delegations/{vt_id}/invoice | main.py:22807 → `scada_admin_view_invoice:22808` |
| GET | /api/scada/vendor-delegations/{vt_id}/invoice/download | main.py:22836 → `scada_admin_download_invoice:22837` |
| GET | /api/scada/vendor-delegations/{vt_id}/resolution-report | main.py:22246 → `scada_admin_view_resolution_report:22247` |
| GET | /api/scada/vendor-delegations/{vt_id}/resolution-report | main.py:22279 → `scada_admin_download_resolution_report:22281` |
| POST | /api/scada/vendor-delegations/{vt_id}/resolution-report | main.py:22405 → `scada_admin_accept_resolution_report:22407` |
| POST | /api/scada/vendor-delegations/{vt_id}/resolution-report | main.py:22420 → `scada_admin_reject_resolution_report:22422` |
| GET | /api/scada/vendors | main.py:21358 → `scada_list_vendors:21359` |

**Caiet de Sarcini — 51 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/caiet/access | main.py:11430 → `get_caiet_access_list:11431` |
| POST | /api/caiet/access | main.py:11442 → `add_caiet_user_access:11443` |
| DELETE | /api/caiet/access/{access_id} | main.py:11456 → `remove_caiet_user_access:11457` |
| GET | /api/caiet/settings | main.py:10900 → `get_caiet_settings:10901` |
| PUT | /api/caiet/settings | main.py:10913 → `update_caiet_settings:10914` |
| GET | /api/caiet/status | main.py:10886 → `get_caiet_feature_status:10887` |
| GET | /api/caiet/templates | main.py:11188 → `list_caiet_templates:11189` |
| POST | /api/caiet/templates | main.py:11259 → `create_caiet_template:11260` |
| GET | /api/caiet/templates/{template_id} | main.py:11353 → `get_caiet_template:11354` |
| PUT | /api/caiet/templates/{template_id} | main.py:11369 → `update_caiet_template:11370` |
| DELETE | /api/caiet/templates/{template_id} | main.py:11386 → `delete_caiet_template:11387` |
| PUT | /api/caiet/templates/{template_id}/default | main.py:11410 → `set_caiet_template_default:11411` |
| POST | /api/caiet/v2/caiet/artifacts/{artifact_id}/sync-back | main.py:19739 → `caiet_v2_sync_back:19740` |
| POST | /api/caiet/v2/caiet/jobs/{job_id}/cancel | main.py:19380 → `caiet_v2_cancel_job:19381` |
| PATCH | /api/caiet/v2/caiet/jobs/{job_id}/clarifications | main.py:19351 → `caiet_v2_clarify:19352` |
| GET | /api/caiet/v2/caiet/{caiet_id}/artifacts | main.py:19317 → `caiet_v2_list_artifacts:19318` |
| POST | /api/caiet/v2/caiet/{caiet_id}/chat | main.py:19495 → `caiet_v2_chat:19496` |
| GET | /api/caiet/v2/caiet/{caiet_id}/chat/history | main.py:19698 → `caiet_v2_chat_history:19699` |
| POST | /api/caiet/v2/caiet/{caiet_id}/generate | main.py:19196 → `caiet_v2_generate_route:19197` |
| POST | /api/caiet/v2/caiet/{caiet_id}/generate-from-chat | main.py:19607 → `caiet_v2_generate_from_chat:19608` |
| GET | /api/caiet/v2/caiet/{caiet_id}/generate/download | main.py:19267 → `caiet_v2_download_artifact:19268` |
| GET | /api/caiet/v2/caiet/{caiet_id}/generate/jobs | main.py:19462 → `caiet_v2_list_jobs:19463` |
| GET | /api/caiet/v2/caiet/{caiet_id}/generate/status/{job_id} | main.py:19235 → `caiet_v2_job_status:19236` |
| GET | /api/caiet/v2/diagnostics | main.py:19820 → `caiet_v2_diagnostics:19821` |
| GET | /api/caiet/v2/docs/{caiet_id}/artifact | main.py:19936 → `caiet_v2_serve_artifact_for_onlyoffice:19937` |
| POST | /api/caiet/v2/docs/{caiet_id}/onlyoffice-callback | main.py:19961 → `caiet_v2_onlyoffice_callback:19962` |
| GET | /api/caiet/v2/docs/{caiet_id}/onlyoffice-config | main.py:19897 → `caiet_v2_onlyoffice_config:19898` |
| GET | /api/caiet/v2/feature-flag | main.py:18624 → `caiet_v2_feature_flag:18625` |
| POST | /api/caiet/v2/generate-master | main.py:20527 → `caiet_v2_generate_master_route:20528` |
| POST | /api/caiet/v2/generate-standalone | main.py:20488 → `caiet_v2_generate_standalone_route:20489` |
| POST | /api/caiet/v2/generator/analyze | main.py:20062 → `caiet_v2_generator_analyze:20063` |
| GET | /api/caiet/v2/generator/artifacts/{filename} | main.py:20573 → `caiet_v2_generator_download:20574` |
| GET | /api/caiet/v2/generator/templates | main.py:20423 → `caiet_v2_generator_list_templates:20424` |
| GET | /api/caiet/v2/generator/templates/{template_dir}/golden-content | main.py:20115 → `caiet_v2_generator_golden_content:20116` |
| GET | /api/caiet/v2/generator/templates/{template_dir}/pages-signed | main.py:20225 → `caiet_v2_generator_pages_signed:20226` |
| GET | /api/caiet/v2/generator/templates/{template_dir}/pages/{filename} | main.py:20169 → `caiet_v2_generator_page_png:20170` |
| GET | /api/caiet/v2/generator/templates/{template_dir}/spec | main.py:20453 → `caiet_v2_generator_get_spec:20454` |
| PUT | /api/caiet/v2/generator/templates/{template_dir}/spec | main.py:20469 → `caiet_v2_generator_put_spec:20470` |
| GET | /api/caiet/v2/generator/templates/{template_dir}/verify | main.py:20089 → `caiet_v2_generator_verify_template:20090` |
| GET | /api/caiet/v2/monitoring/counters | main.py:19798 → `caiet_v2_monitoring_counters:19799` |
| GET | /api/caiet/v2/templates | main.py:18763 → `caiet_v2_list_templates:18764` |
| POST | /api/caiet/v2/templates/upload | main.py:18674 → `caiet_v2_upload_template:18675` |
| GET | /api/caiet/v2/templates/{template_id}/file | main.py:18642 → `caiet_v2_get_template_file:18643` |
| GET | /api/caiet/v2/templates/{template_id}/verify-pages | main.py:20268 → `caiet_v2_template_verify_pages:20269` |
| GET | /api/caiet/v2/templates/{template_id}/verify-pages/{filename} | main.py:20381 → `caiet_v2_template_verify_page_png:20382` |
| GET | /api/caiet/v2/templates/{template_id}/zone-map | main.py:18787 → `caiet_v2_get_zone_map:18788` |
| PUT | /api/caiet/v2/templates/{template_id}/zone-map | main.py:18860 → `caiet_v2_put_zone_map:18861` |
| GET | /api/caiet/v2/templates/{template_id}/zone-map/history | main.py:18805 → `caiet_v2_get_zone_map_history:18806` |
| POST | /api/caiet/v2/templates/{template_id}/zone-map/restore | main.py:18833 → `caiet_v2_restore_zone_map:18834` |
| PATCH | /api/caiet/v2/templates/{template_id}/zones/{zone_id} | main.py:19045 → `caiet_v2_patch_zone:19046` |
| POST | /api/caiet/v2/verify-content | main.py:20146 → `caiet_v2_verify_content_route:20147` |

**Caiet de Sarcini — 11 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/caiete | main.py:10929 → `list_caiete:10930` |
| POST | /api/caiete | main.py:10960 → `create_caiet:10961` |
| GET | /api/caiete/{caiet_id} | main.py:10943 → `get_caiet:10944` |
| PUT | /api/caiete/{caiet_id} | main.py:10974 → `update_caiet:10975` |
| DELETE | /api/caiete/{caiet_id} | main.py:10992 → `delete_caiet:10993` |
| POST | /api/caiete/{caiet_id}/answer-questions | main.py:11168 → `caiet_answer_questions:11169` |
| POST | /api/caiete/{caiet_id}/chat | main.py:11133 → `caiet_chat:11134` |
| POST | /api/caiete/{caiet_id}/export | main.py:11010 → `export_caiet:11011` |
| POST | /api/caiete/{caiet_id}/export-docx | main.py:11045 → `export_caiet_docx:11046` |
| POST | /api/caiete/{caiet_id}/import-docx | main.py:11078 → `import_caiet_docx:11079` |
| POST | /api/caiete/{caiet_id}/stream | main.py:11150 → `caiet_stream:11151` |

**Tichete portal — 29 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/tickets | main.py:1900 → `create_ticket:1901` |
| GET | /api/tickets | main.py:2054 → `search_tickets:2055` |
| GET | /api/tickets/for-agent/{user_id} | main.py:8359 → `get_tickets_for_agent:8360` |
| GET | /api/tickets/{ticket_id} | main.py:1945 → `get_ticket:1946` |
| GET | /api/tickets/{ticket_id} | main.py:2037 → `get_ticket_by_id:2038` |
| PUT | /api/tickets/{ticket_id} | main.py:2095 → `update_ticket:2096` |
| DELETE | /api/tickets/{ticket_id} | main.py:2198 → `delete_ticket:2199` |
| POST | /api/tickets/{ticket_id}/assign-agent | main.py:2553 → `assign_agent_by_admin:2554` |
| POST | /api/tickets/{ticket_id}/assign/agent/{agent_id} | main.py:2529 → `assign_agent:2530` |
| POST | /api/tickets/{ticket_id}/assign/team/{team_id} | main.py:2681 → `assign_team:2682` |
| PUT | /api/tickets/{ticket_id}/attachment-visibility | main.py:13675 → `update_attachment_visibility:13676` |
| GET | /api/tickets/{ticket_id}/available-agents | main.py:2643 → `get_available_agents_for_ticket:2644` |
| POST | /api/tickets/{ticket_id}/claim | main.py:8248 → `claim_ticket:8249` |
| POST | /api/tickets/{ticket_id}/claim/{user_id} | main.py:8273 → `claim_ticket_for_user:8274` |
| POST | /api/tickets/{ticket_id}/close | main.py:3119 → `close_ticket:3120` |
| POST | /api/tickets/{ticket_id}/comments | main.py:2957 → `add_comment:2958` |
| GET | /api/tickets/{ticket_id}/comments | main.py:3073 → `get_comments:3074` |
| GET | /api/tickets/{ticket_id}/download-attachments | main.py:1822 → `download_all_attachments:1823` |
| PUT | /api/tickets/{ticket_id}/extend-sla | main.py:2423 → `extend_ticket_sla:2424` |
| POST | /api/tickets/{ticket_id}/extend-sla | main.py:13709 → `extend_ticket_sla_v2:13710` |
| GET | /api/tickets/{ticket_id}/history | main.py:2355 → `get_ticket_history:2356` |
| PUT | /api/tickets/{ticket_id}/priority | main.py:2313 → `update_ticket_priority:2314` |
| POST | /api/tickets/{ticket_id}/reopen | main.py:3151 → `reopen_ticket:3152` |
| POST | /api/tickets/{ticket_id}/reopen-decision | main.py:3269 → `decide_reopen_request:3270` |
| POST | /api/tickets/{ticket_id}/reopen-request | main.py:3191 → `create_reopen_request:3192` |
| POST | /api/tickets/{ticket_id}/resolve | main.py:3084 → `resolve_ticket:3085` |
| PUT | /api/tickets/{ticket_id}/status | main.py:2212 → `update_ticket_status:2213` |
| POST | /api/tickets/{ticket_id}/transfer | main.py:2705 → `transfer_ticket:2706` |
| POST | /api/tickets/{ticket_id}/transfer-decision | main.py:2814 → `decide_transfer:2815` |

**Tichete vendor — 31 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/vendor-tickets | main.py:12306 → `get_vendor_tickets:12307` |
| GET | /api/vendor-tickets/all | main.py:12217 → `get_all_vendor_tickets:12218` |
| GET | /api/vendor-tickets/by-original/{ticket_id} | main.py:14285 → `get_vendor_ticket_by_original:14286` |
| POST | /api/vendor-tickets/delegate | main.py:12027 → `delegate_ticket_to_vendor:12028` |
| POST | /api/vendor-tickets/transfer | main.py:12080 → `transfer_vendor_ticket:12081` |
| POST | /api/vendor-tickets/{ticket_id}/chat/upload | main.py:14424 → `upload_vendor_chat_file:14425` |
| GET | /api/vendor-tickets/{ticket_id}/internal-notes | main.py:14370 → `get_vendor_internal_notes:14371` |
| POST | /api/vendor-tickets/{ticket_id}/internal-notes | main.py:14388 → `create_vendor_internal_note:14389` |
| PUT | /api/vendor-tickets/{ticket_id}/read-state | main.py:14466 → `update_vendor_chat_read_state:14467` |
| GET | /api/vendor-tickets/{ticket_id}/read-state | main.py:14491 → `get_vendor_chat_read_state:14492` |
| GET | /api/vendor-tickets/{vendor_ticket_id} | main.py:12383 → `get_vendor_ticket_detail:12384` |
| GET | /api/vendor-tickets/{vendor_ticket_id}/attachments | main.py:12451 → `get_vendor_ticket_attachments:12452` |
| GET | /api/vendor-tickets/{vendor_ticket_id}/attachments/{att_id}/download | main.py:12504 → `download_vendor_ticket_scada_attachment_tert:12505` |
| GET | /api/vendor-tickets/{vendor_ticket_id}/chat | main.py:12841 → `get_vendor_chat:12842` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/chat | main.py:12863 → `post_vendor_chat_message:12864` |
| GET | /api/vendor-tickets/{vendor_ticket_id}/chat/export-pdf | main.py:13549 → `export_vendor_chat_pdf:13550` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/deviz | main.py:14071 → `upload_vendor_deviz:14072` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/deviz/tert | main.py:14120 → `upload_vendor_deviz_tert_portal:14121` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/invoice | main.py:22580 → `scada_vendor_upload_invoice:22581` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/invoice-send | main.py:22704 → `scada_vendor_send_invoice:22705` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/invoice-send/tert | main.py:22518 → `scada_vendor_send_invoice_tert:22519` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/invoice/tert | main.py:22480 → `scada_vendor_upload_invoice_tert:22481` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/reopen-decision | main.py:12725 → `decide_vendor_ticket_reopen:12726` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/reopen-request | main.py:12604 → `request_vendor_ticket_reopen:12605` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/resolution-report | main.py:22108 → `scada_vendor_upload_resolution_report:22109` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/resolution-report/tert | main.py:22440 → `scada_vendor_upload_resolution_report_tert:22441` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/sla-extension-decision | main.py:13831 → `decide_vendor_sla_extension:13832` |
| POST | /api/vendor-tickets/{vendor_ticket_id}/sla-extension-request | main.py:13774 → `vendor_request_sla_extension:13775` |
| PUT | /api/vendor-tickets/{vendor_ticket_id}/status | main.py:12537 → `update_vendor_ticket_status:12538` |
| PUT | /api/vendor-tickets/{vendor_ticket_id}/toggle-requester | main.py:12938 → `toggle_requester_in_vendor_chat:12939` |
| GET | /api/vendor-tickets/{vendor_ticket_id}/transfer-history | main.py:13518 → `get_vendor_transfer_history:13519` |

**Vendor — rapoarte — 8 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/vendor-reports/access | main.py:14182 → `get_vendor_report_access:14183` |
| PUT | /api/vendor-reports/access | main.py:14195 → `update_vendor_report_access:14196` |
| GET | /api/vendor-reports/check-access/{user_email} | main.py:14214 → `check_vendor_report_access:14215` |
| GET | /api/vendor-reports/leaderboard | main.py:14259 → `get_vendor_leaderboard:14260` |
| GET | /api/vendor-reports/peer-comparison | main.py:14330 → `get_vendor_peer_comparison:14331` |
| GET | /api/vendor-reports/stats | main.py:14235 → `get_vendor_report_stats:14236` |
| GET | /api/vendor-reports/tickets | main.py:14268 → `get_vendor_tickets_report:14269` |
| GET | /api/vendor-reports/vendor-detail | main.py:14344 → `get_vendor_detail_breakdown:14345` |

**Vendor — 2FA — 3 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/vendor-2fa/generate | main.py:11938 → `terti_2fa_generate:11939` |
| GET | /api/vendor-2fa/status | main.py:11918 → `terti_2fa_status:11919` |
| POST | /api/vendor-2fa/verify | main.py:11963 → `terti_2fa_verify:11964` |

**Vendor — apeluri — 2 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/vendor-calls/for-ticket/{vendor_ticket_id} | main.py:14601 → `get_vendor_calls_for_ticket:14602` |
| POST | /api/vendor-calls/schedule | main.py:14549 → `schedule_vendor_call:14550` |

**Vendor — dashboard — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/vendor-dashboard/kpi | main.py:14303 → `get_vendor_dashboard_kpi:14304` |

**Vendor — acces — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/vendor-access/check/{user_email} | main.py:14512 → `check_vendor_access:14513` |

**Vendor — webhook — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/vendor-webhook | main.py:12960 → `vendor_webhook:12961` |

**Vendors — 7 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/vendors | main.py:11736 → `list_vendors:11737` |
| POST | /api/vendors | main.py:11773 → `create_vendor:11774` |
| GET | /api/vendors/by-application/{application_id} | main.py:12010 → `get_vendors_for_application:12011` |
| PUT | /api/vendors/{vendor_id} | main.py:11806 → `update_vendor:11807` |
| DELETE | /api/vendors/{vendor_id} | main.py:11817 → `delete_vendor:11818` |
| POST | /api/vendors/{vendor_id}/reset-password | main.py:11827 → `reset_vendor_password:11828` |
| PUT | /api/vendors/{vendor_id}/toggle-2fa | main.py:11850 → `toggle_vendor_2fa:11851` |

**Quiz /Training — 23 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/quiz | main.py:15936 → `list_quizzes:15937` |
| POST | /api/quiz | main.py:15945 → `create_quiz:15946` |
| DELETE | /api/quiz/answers/{answer_id} | main.py:16144 → `delete_answer:16145` |
| POST | /api/quiz/answers/{answer_id}/reactions | main.py:16160 → `add_reaction:16161` |
| DELETE | /api/quiz/answers/{answer_id}/reactions | main.py:16174 → `remove_reaction:16175` |
| GET | /api/quiz/config | main.py:15908 → `get_quiz_config:15909` |
| PUT | /api/quiz/config | main.py:15920 → `update_quiz_config:15921` |
| GET | /api/quiz/invite/resolve | main.py:16223 → `resolve_invite_token:16224` |
| GET | /api/quiz/sessions/{session_id} | main.py:16010 → `get_session:16011` |
| POST | /api/quiz/sessions/{session_id}/end | main.py:16037 → `end_session:16038` |
| POST | /api/quiz/sessions/{session_id}/join | main.py:16052 → `join_session:16053` |
| GET | /api/quiz/sessions/{session_id}/leaderboard | main.py:16189 → `get_leaderboard:16190` |
| POST | /api/quiz/sessions/{session_id}/next | main.py:16088 → `next_question:16089` |
| GET | /api/quiz/sessions/{session_id}/participants | main.py:16076 → `get_participants:16077` |
| POST | /api/quiz/sessions/{session_id}/questions/{question_id}/answer | main.py:16117 → `submit_answer:16118` |
| GET | /api/quiz/sessions/{session_id}/questions/{question_id}/answers | main.py:16133 → `get_question_answers:16134` |
| POST | /api/quiz/sessions/{session_id}/reveal/{question_id} | main.py:16101 → `reveal_answer:16102` |
| POST | /api/quiz/sessions/{session_id}/rotate-code | main.py:16023 → `rotate_access_code:16024` |
| GET | /api/quiz/{quiz_id} | main.py:15955 → `get_quiz:15956` |
| PUT | /api/quiz/{quiz_id} | main.py:15968 → `update_quiz:15969` |
| DELETE | /api/quiz/{quiz_id} | main.py:15982 → `delete_quiz:15983` |
| POST | /api/quiz/{quiz_id}/invite | main.py:16200 → `send_invitations:16201` |
| POST | /api/quiz/{quiz_id}/sessions | main.py:15997 → `create_session:15998` |

**AquaMeet (live 1:N) — 18 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/aquameet/admin/kpi | main.py:26737 → `aquameet_admin_kpi:26738` |
| GET | /api/aquameet/admin/overview | main.py:26715 → `aquameet_admin_overview:26716` |
| GET | /api/aquameet/admin/sessions/{session_id} | main.py:26755 → `aquameet_admin_session_detail:26756` |
| POST | /api/aquameet/calls/start | main.py:26294 → `aquameet_start_call:26295` |
| GET | /api/aquameet/calls/{session_id}/chat | main.py:26454 → `aquameet_chat_history:26455` |
| POST | /api/aquameet/calls/{session_id}/end | main.py:26428 → `aquameet_end_call:26429` |
| POST | /api/aquameet/calls/{session_id}/join | main.py:26382 → `aquameet_join_call:26383` |
| POST | /api/aquameet/calls/{session_id}/leave | main.py:26412 → `aquameet_leave_call:26413` |
| POST | /api/aquameet/calls/{session_id}/participants | main.py:26474 → `aquameet_add_participants:26475` |
| GET | /api/aquameet/config | main.py:26584 → `aquameet_get_config:26585` |
| PUT | /api/aquameet/config | main.py:26602 → `aquameet_put_config:26603` |
| GET | /api/aquameet/history | main.py:26703 → `aquameet_history:26704` |
| POST | /api/aquameet/meetings | main.py:26668 → `aquameet_create_meeting:26669` |
| GET | /api/aquameet/meetings/mine | main.py:26694 → `aquameet_meetings_mine:26695` |
| POST | /api/aquameet/meetings/{meeting_id}/cancel | main.py:26516 → `aquameet_cancel_meeting:26517` |
| GET | /api/aquameet/online-ids | main.py:4135 → `users_online_ids:4136` |
| GET | /api/aquameet/settings | main.py:26631 → `aquameet_get_settings:26632` |
| PUT | /api/aquameet/settings | main.py:26644 → `aquameet_put_settings:26645` |

**Apeluri video/video-call — 8 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/calls/schedule | main.py:9207 → `schedule_video_call:9208` |
| GET | /api/calls/ticket/{ticket_id} | main.py:9305 → `get_calls_for_ticket:9306` |
| GET | /api/calls/upcoming | main.py:9374 → `get_upcoming_calls:9375` |
| GET | /api/calls/{call_id} | main.py:9410 → `get_call_by_id:9411` |
| DELETE | /api/calls/{call_id} | main.py:9693 → `cancel_call:9694` |
| POST | /api/calls/{call_id}/end | main.py:9512 → `end_call:9513` |
| POST | /api/calls/{call_id}/end-beacon | main.py:9571 → `end_call_beacon:9572` |
| POST | /api/calls/{call_id}/start | main.py:9452 → `start_call:9453` |

**Video public (token/embed) — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/video/calls | main.py:25297 → `video_calls_for_ticket:25298` |

**Video public (token/embed) — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/videos/public-link | main.py:4871 → `create_public_video_link:4872` |

**Video public (token/embed) — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /video-embed/{token}/{api_key} | main.py:5208 → `get_video_embed_with_key:5209` |

**WebSocket — 5 rute**

| METHOD | PATH | handler |
|---|---|---|
| WEBSOCKET | /ws/aquameet/{session_id} | main.py:26852 → `aquameet_ws_endpoint:26853` |
| WEBSOCKET | /ws/call/{call_id}/{role} | main.py:10332 → `websocket_call_signaling:10333` |
| GET | /ws/stats | websocket_routes.py:841 → `websocket_stats:842` |
| WEBSOCKET | /ws/vendor_{vendor_id} | websocket_routes.py:680 → `vendor_websocket_endpoint:681` |
| WEBSOCKET | /ws/{user_id} | websocket_routes.py:378 → `websocket_endpoint:379` |

**WebSocket (token) — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/ws-token | main.py:3491 → `create_ws_token:3492` |

**Formulare — 21 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/forms | main.py:5295 → `list_forms:5296` |
| POST | /api/forms | main.py:5307 → `create_form:5308` |
| GET | /api/forms/{form_id} | main.py:5340 → `get_form:5341` |
| PUT | /api/forms/{form_id} | main.py:5353 → `update_form:5354` |
| DELETE | /api/forms/{form_id} | main.py:5955 → `delete_form:5956` |
| GET | /api/forms/{form_id}/all-answers | main.py:6028 → `get_all_answers:6029` |
| POST | /api/forms/{form_id}/announcement | main.py:5474 → `send_form_announcement:5475` |
| POST | /api/forms/{form_id}/answers | main.py:5991 → `submit_form_answers:5992` |
| POST | /api/forms/{form_id}/check-duplicate | main.py:6156 → `check_duplicate_name:6157` |
| POST | /api/forms/{form_id}/close | main.py:5374 → `close_form:5375` |
| GET | /api/forms/{form_id}/my-answers | main.py:6016 → `get_my_answers:6017` |
| GET | /api/forms/{form_id}/questions | main.py:5976 → `get_form_questions:5977` |
| PUT | /api/forms/{form_id}/questions | main.py:5981 → `update_form_questions:5982` |
| GET | /api/forms/{form_id}/recipients | main.py:5416 → `get_form_recipients:5417` |
| POST | /api/forms/{form_id}/reopen | main.py:5396 → `reopen_form:5397` |
| GET | /api/forms/{form_id}/report | main.py:6047 → `get_form_report:6048` |
| POST | /api/forms/{form_id}/share-email | main.py:5766 → `share_form_by_email:5767` |
| GET | /api/forms/{form_id}/table | main.py:6117 → `get_table_data:6118` |
| POST | /api/forms/{form_id}/table/cell | main.py:6067 → `save_table_cell:6068` |
| GET | /api/forms/{form_id}/table/export | main.py:6137 → `export_table_data:6138` |
| POST | /api/forms/{form_id}/table/row | main.py:6092 → `save_table_row:6093` |

**Procese — 19 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/processes | main.py:14894 → `list_processes:14895` |
| POST | /api/processes | main.py:14904 → `create_process:14905` |
| GET | /api/processes/custom | main.py:14839 → `list_custom_processes:14840` |
| POST | /api/processes/custom/install | main.py:14754 → `install_custom_process:14755` |
| POST | /api/processes/custom/validate | main.py:14707 → `validate_custom_process:14708` |
| DELETE | /api/processes/custom/{process_id} | main.py:14860 → `uninstall_custom_process:14861` |
| GET | /api/processes/executions/{execution_id} | main.py:15032 → `get_process_execution:15033` |
| DELETE | /api/processes/executions/{execution_id} | main.py:15046 → `delete_process_execution:15047` |
| POST | /api/processes/executions/{execution_id}/cancel | main.py:15157 → `cancel_process_execution:15158` |
| GET | /api/processes/executions/{execution_id}/download/{filename} | main.py:15257 → `download_process_output:15258` |
| GET | /api/processes/status | main.py:14915 → `check_process_access:14916` |
| GET | /api/processes/template/download | main.py:14687 → `download_process_template:14688` |
| GET | /api/processes/types | main.py:14888 → `get_process_types:14889` |
| GET | /api/processes/{process_id} | main.py:14937 → `get_process:14938` |
| PUT | /api/processes/{process_id} | main.py:14950 → `update_process:14951` |
| DELETE | /api/processes/{process_id} | main.py:14965 → `delete_process:14966` |
| GET | /api/processes/{process_id}/executions | main.py:15018 → `get_process_executions:15019` |
| POST | /api/processes/{process_id}/trigger | main.py:15062 → `trigger_process:15063` |
| POST | /api/processes/{process_id}/upload | main.py:15196 → `upload_process_files:15197` |

**Workflow — 3 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/workflow/auto-assign/{ticket_id} | main.py:4392 → `auto_assign_ticket:4393` |
| POST | /api/workflow/escalate/{ticket_id} | main.py:4405 → `escalate_ticket:4406` |
| GET | /api/workflow/sla/breach-check | main.py:4418 → `check_sla_breaches:4419` |

**Reportaje/Reporting — 19 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/reporting/ad-sync | main.py:8647 → `sync_ad_users:8648` |
| GET | /api/reporting/agents | main.py:8927 → `get_agents_list:8928` |
| GET | /api/reporting/check-video-progress | main.py:9002 → `check_video_progress:9003` |
| GET | /api/reporting/daily-logins | main.py:8767 → `get_daily_logins_stats:8768` |
| GET | /api/reporting/document-stats | main.py:8697 → `get_document_statistics:8698` |
| GET | /api/reporting/filters/applications | main.py:8974 → `get_applications_filter:8975` |
| GET | /api/reporting/filters/departments | main.py:8988 → `get_departments_filter:8989` |
| GET | /api/reporting/leaderboard | main.py:8779 → `get_combined_leaderboard:8780` |
| GET | /api/reporting/monthly-document-activity | main.py:8842 → `get_monthly_document_activity:8843` |
| GET | /api/reporting/monthly-ticket-activity | main.py:8870 → `get_monthly_ticket_activity:8871` |
| GET | /api/reporting/monthly-video-activity | main.py:8814 → `get_monthly_video_activity:8815` |
| GET | /api/reporting/ticket-details | main.py:8942 → `get_ticket_details_by_filter:8943` |
| GET | /api/reporting/ticket-kpi | main.py:8898 → `get_ticket_kpi:8899` |
| GET | /api/reporting/ticket-stats | main.py:8732 → `get_ticket_statistics:8733` |
| POST | /api/reporting/track/document | main.py:9076 → `track_document_progress:9077` |
| POST | /api/reporting/track/login | main.py:9098 → `track_user_login:9099` |
| POST | /api/reporting/track/video | main.py:9037 → `track_video_progress:9038` |
| POST | /api/reporting/verify-access | main.py:8630 → `verify_reporting_access:8631` |
| GET | /api/reporting/video-stats | main.py:8662 → `get_video_statistics:8663` |

**Dashboard — 6 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/dashboard/agents/performance | main.py:4509 → `get_agent_performance:4510` |
| GET | /api/dashboard/export/csv | main.py:4529 → `export_tickets_csv:4530` |
| GET | /api/dashboard/sla/breach-rate | main.py:4519 → `get_sla_breach_rate:4520` |
| GET | /api/dashboard/summary | main.py:4479 → `get_dashboard_summary:4480` |
| GET | /api/dashboard/tickets/by-priority | main.py:4499 → `get_tickets_by_priority:4500` |
| GET | /api/dashboard/tickets/by-status | main.py:4489 → `get_tickets_by_status:4490` |

**Canvas — 11 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/canvas/config | main.py:15425 → `get_canvas_config:15426` |
| GET | /api/canvas/projects | main.py:15453 → `list_canvas_projects:15454` |
| POST | /api/canvas/projects | main.py:15466 → `create_canvas_project:15467` |
| GET | /api/canvas/projects/{project_id} | main.py:15487 → `get_canvas_project:15488` |
| PUT | /api/canvas/projects/{project_id} | main.py:15503 → `update_canvas_project:15504` |
| DELETE | /api/canvas/projects/{project_id} | main.py:15521 → `delete_canvas_project:15522` |
| POST | /api/canvas/projects/{project_id}/clone | main.py:15583 → `clone_canvas_project:15584` |
| POST | /api/canvas/projects/{project_id}/share | main.py:15537 → `share_canvas_project:15538` |
| DELETE | /api/canvas/projects/{project_id}/share/{target_email:path} | main.py:15566 → `revoke_canvas_share:15567` |
| POST | /api/canvas/projects/{project_id}/thumbnail | main.py:15600 → `upload_canvas_thumbnail:15601` |
| GET | /api/canvas/templates | main.py:15629 → `get_canvas_templates:15630` |

**Categorii — 5 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/categories | main.py:4554 → `list_categories:4555` |
| POST | /api/categories | main.py:4580 → `create_category:4581` |
| GET | /api/categories/{category_id} | main.py:4608 → `get_category:4609` |
| PUT | /api/categories/{category_id} | main.py:4629 → `update_category:4630` |
| DELETE | /api/categories/{category_id} | main.py:4658 → `delete_category:4659` |

**Aplicații (registry) — 5 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/applications | main.py:4676 → `list_applications:4677` |
| POST | /api/applications | main.py:4733 → `create_application:4734` |
| GET | /api/applications/{app_id} | main.py:4771 → `get_application:4772` |
| PUT | /api/applications/{app_id} | main.py:4793 → `update_application:4794` |
| DELETE | /api/applications/{app_id} | main.py:4827 → `delete_application:4828` |

**Upload — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/upload | main.py:1687 → `upload_file:1688` |

**Upload — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/uploads/backgrounds/{filename} | main.py:6721 → `get_background_image:6722` |

**Fișiere — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/files/{filename:path} | main.py:1768 → `get_file:1769` |

**Assets — 7 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/assets | main.py:4337 → `create_asset:4338` |
| GET | /api/assets/tag/{asset_tag} | main.py:4344 → `get_asset_by_tag:4345` |
| GET | /api/assets/user/{user_id} | main.py:4376 → `get_assets_by_user:4377` |
| GET | /api/assets/{asset_id} | main.py:4353 → `get_asset:4354` |
| POST | /api/assets/{asset_id}/link/ticket/{ticket_id} | main.py:4369 → `link_asset_to_ticket:4370` |
| PUT | /api/assets/{asset_id}/status | main.py:4362 → `update_asset_status:4363` |
| GET | /api/assets/{asset_id}/tickets | main.py:4383 → `get_ticket_history_for_asset:4384` |

**Unsplash (imagini stock) — 3 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/unsplash/download-trigger | main.py:15800 → `unsplash_download_trigger:15801` |
| GET | /api/unsplash/editorial | main.py:15763 → `unsplash_editorial:15764` |
| GET | /api/unsplash/search | main.py:15720 → `unsplash_search:15721` |

**Theme-uri UI — 2 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/themes/public | main.py:6879 → `get_public_themes:6880` |
| GET | /api/themes/{slug}/colors | main.py:6885 → `get_theme_colors_by_slug:6886` |

**Notificări — 4 rute**

| METHOD | PATH | handler |
|---|---|---|
| POST | /api/notifications/send | main.py:4464 → `send_notification:4465` |
| GET | /api/notifications/user/{user_id} | main.py:4443 → `get_user_notifications:4444` |
| GET | /api/notifications/user/{user_id}/unread | main.py:4450 → `get_unread_notifications:4451` |
| PUT | /api/notifications/{notification_id}/read | main.py:4457 → `mark_notification_as_read:4458` |

**Stirling-PDF (doc tools) — 5 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/stirling-pdf/config | main.py:15389 → `get_stirling_config:15390` |
| PUT | /api/stirling-pdf/config | main.py:15395 → `update_stirling_config:15396` |
| POST | /api/stirling-pdf/execute/{category}/{tool_id} | main.py:15310 → `stirling_pdf_execute:15311` |
| GET | /api/stirling-pdf/health | main.py:15296 → `stirling_pdf_health:15297` |
| GET | /api/stirling-pdf/tools | main.py:15303 → `stirling_pdf_tools:15304` |

**TERTI (integrare) — 4 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/terti-config | main.py:11490 → `get_terti_config:11491` |
| POST | /api/terti-config/generate-token | main.py:11551 → `generate_terti_api_token:11552` |
| PUT | /api/terti-config/settings | main.py:11607 → `update_terti_app_url:11608` |
| GET | /api/terti-config/status | main.py:11586 → `get_terti_status:11587` |

**Comentarii — 3 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/comments | main.py:6168 → `list_comments:6169` |
| POST | /api/comments | main.py:6195 → `create_comment_direct:6196` |
| PUT | /api/comments/{comment_id}/attachment-visibility | main.py:13691 → `update_comment_attachment_visibility:13692` |

**Public — 2 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/public/video/{token} | main.py:4935 → `get_public_video_info:4936` |
| GET | /api/public/video/{token}/embed | main.py:4957 → `get_public_video_embed:4958` |

**GDPR — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/gdpr/version | main.py:3701 → `get_gdpr_current_version:3702` |

**Sentry (diag) — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/sentry-test | main.py:1058 → `sentry_test:1059` |

**Utilizatori — 1 rute**

| METHOD | PATH | handler |
|---|---|---|
| GET | /api/user/agent-status/{user_email} | main.py:7749 → `get_user_agent_status:7750` |


> Sursă verbatim: rutele au fost extrase prin parsare regex strictă `@app.(method)("path")` + prima funcție `def` după decorator; fișier intermediar nedepozitat în repo.
## 3. Servicii — backend/services/

- **54** module .py în `backend/services/` (root) + **11** în `backend/services/aquakeys/` (2664 linii), total **35302 linii**; `__init__.py` (0 linii) netratat.



| Fișier | Ln | Rol (sursă: docstring/grep) |
|---|---|---|
| `services/ai_service.py` | 2079 | AquaAI Assistant: conexiuni AI din tabelul ai_settings (get_settings ai_service.py:46), apel per connection-type cu fallback host-Docker (:1166), streaming token, fallback regex/timeout |
| `services/asset_service.py` | 129 | Manage assets portal (asset_service.py:1) |
| `services/audit_service.py` | 143 | Audit GDPR Art.30 (audit_service.py:1) |
| `services/auth_service.py` | 618 | Autentificare portal: sesiuni/JWT, Azure AD (MSAL) + credențiale locale, 2FA hook |
| `services/data_export_service.py` | 150 | GDPR export Art.20 (data_export_service.py:1) |
| `services/email_service.py` | 1529 | SMTP infrastructură portal (EMAIL_SETTINGS_FILE=data/email_settings.json :33; credențiale migrate în secret_store de init_database.py:680-708) — 1 string org → placeholder |
| `services/gotenberg_client.py` | 92 | Client Gotenberg → PDF (caiet v2 integrity gate, gotenberg_client.py:1) |
| `services/notification_service.py` | 452 | Notificări in-app/email portal (notification_service.py:1) |
| `services/pdf_fonts.py` | 41 | Helper diacritice românești pt. reportlab (pdf_fonts.py:1) |
| `services/retention_service.py` | 186 | GDPR retention checker Art.5(1)(e) (retention_service.py:1) |
| `services/secret_store.py` | 84 | KV criptat Postgres+Fernet (pattern setting securizat; secret_store.py:1) |
| `services/stirling_pdf_service.py` | 642 | Wrapper Stirling-PDF (operații PDF generice; rute /stirling-pdf) |
| `services/theme_service.py` | 256 | Theme-uri UI portal (theme_service.py:1) |
| `services/twofa_service.py` | 185 | 2FA infrastructură portal (twofa_service.py:1) |
| `services/twofa_store.py` | 96 | Store 2FA (twofa_store.py:1) |

### 3.2 APP-SPECIFIC (module de business ale portalului)

**Modul Caiet de Sarcini (caiet/v2, DOCX+RAG) — 16 fișiere:**

| Fișier | Ln | Rol |
|---|---|---|
| `services/caiet_agents.py` | 1650 | Modul Caiet de Sarcini |
| `services/caiet_agents_v2.py` | 1330 | Modul Caiet de Sarcini |
| `services/caiet_docx_assembler.py` | 1648 | Modul Caiet de Sarcini |
| `services/caiet_docx_clean.py` | 88 | Modul Caiet de Sarcini |
| `services/caiet_docx_normalizer.py` | 236 | Modul Caiet de Sarcini |
| `services/caiet_generator.py` | 337 | Modul Caiet de Sarcini |
| `services/caiet_monitoring.py` | 134 | Modul Caiet de Sarcini |
| `services/caiet_ollama_client.py` | 343 | Modul Caiet de Sarcini |
| `services/caiet_ollama_remote.py` | 233 | Modul Caiet de Sarcini |
| `services/caiet_onlyoffice_service.py` | 344 | Modul Caiet de Sarcini |
| `services/caiet_orchestrator.py` | 312 | Modul Caiet de Sarcini |
| `services/caiet_prompts_improved.py` | 369 | Modul Caiet de Sarcini |
| `services/caiet_rag_service.py` | 201 | Modul Caiet de Sarcini |
| `services/caiet_service.py` | 2556 | Generator Caiet de Sarcini v1: streaming Ollama/OpenAI-compat /api/chat (:489,:1021), get_settings (tabel caiet_settings, models.py:1230) |
| `services/caiet_v2_runner.py` | 2064 | Modul Caiet de Sarcini |
| `services/caiet_zone_service.py` | 342 | Modul Caiet de Sarcini |

**Modul SCADA (dispecerizare, minute, KPI, backup) — 8 fișiere:**

| Fișier | Ln | Rol |
|---|---|---|
| `services/scada_backup_service.py` | 286 | Modul SCADA — scada_backup |
| `services/scada_dispatch_service.py` | 2232 | Business logic Centru SCADA — dispecerizare alarme (docstring :1) |
| `services/scada_email_helpers.py` | 103 | Modul SCADA — scada_email_helpers.py |
| `services/scada_kpi_service.py` | 534 | Modul SCADA — scada_kpi |
| `services/scada_names.py` | 55 | Denumiri afișate profile SCADA (scada_names.py:1) |
| `services/scada_pipeline_service.py` | 250 | Modul SCADA — scada_pipeline |
| `services/scada_sla_service.py` | 84 | Modul SCADA — scada_sla |
| `services/scada_storage.py` | 254 | Modul SCADA — scada_storage.py |

**Modul AquaKeys — services/aquakeys/ (11 module + __init__.py):**

| Fișier | Ln | Rol |
|---|---|---|
| `services/aquakeys/alert_service.py` | 913 | Alerte module aquakeys |
| `services/aquakeys/assignee_service.py` | 349 | Atribuiri |
| `services/aquakeys/comment_service.py` | 62 | Comentarii |
| `services/aquakeys/custom_field_service.py` | 229 | Câmpuri custom |
| `services/aquakeys/document_service.py` | 72 | Documente |
| `services/aquakeys/encryption.py` | 23 | Criptare licențe |
| `services/aquakeys/import_export_service.py` | 462 | Import/export |
| `services/aquakeys/license_service.py` | 242 | Licențe (AQUAKEYS_LICENSE_KEY_SECRET) |
| `services/aquakeys/notification_helper.py` | 141 | Notificări modul |
| `services/aquakeys/permissions.py` | 109 | Permisiuni |
| `services/aquakeys/settings_service.py` | 62 | Setări modul (tabel aquakeys_settings) |

**Module portal (core features) — 13 fișiere:**

| Fișier | Ln | Rol |
|---|---|---|
| `services/aquameet_service.py` | 1035 | aquameet |
| `services/canva_service.py` | 779 | canva |
| `services/dashboard_service.py` | 261 | dashboard |
| `services/form_service.py` | 569 | form |
| `services/process_service.py` | 462 | process |
| `services/process_validator.py` | 324 | process_validator.py |
| `services/quiz_service.py` | 1073 | quiz |
| `services/reporting_service.py` | 1097 | Rapoarte portal (module reporting) |
| `services/signaling_service.py` | 284 | signaling |
| `services/ticket_service.py` | 400 | ticket |
| `services/vendor_service.py` | 1678 | Management vendors/tichete vendor; referințe SCADA încorporate (vendor_service.py:63,158) — hibrid modul portal+scada |
| `services/video_call_service.py` | 760 | video_call |
| `services/workflow_service.py` | 168 | workflow |

### 3.3 AQUATIM-SPECIFIC (strâns legate de organizație Aquatim)

| Fișier | Ln | Motiv |
|---|---|---|
| `services/scada_minutes_docx.py` | 687 | Minută corporativă AQUATIM — generator DOCX determinist (docstring scada_minutes_docx.py:1; 6 stringuri 'aquatim') |
| `services/terti_sync_service.py` | 394 | Sincronizare cu portalul TERTI (vendor Aquatim): TERTI_APP_URL/TERTI_SECRET_KEY (config.py:78-80, docker-compose.yml:232-240) |

- Verificare acoperire: 54/54 clasa explicit + leftover = []
## 4. Bază de date + Settings

- **Engine**: `create_async_engine(settings.DATABASE_URL, pool_size=20, max_overflow=10, pool_pre_ping=True, pool_recycle=3600)` — backend/database.py:4-15; `AsyncSessionLocal = async_sessionmaker(...)` + `Base = declarative_base()` + dep. FastAPI `get_db` (database.py:20-34).
- **Settings (env)**: `class Settings(BaseSettings)` — backend/config.py:10; validări anti-placeholder SECRET_KEY min. 32 char, entropie ≥8 (config.py:113-146); DATABASE_URL obligatoriu (config.py:177-185).
- **Migrații**: `backend/migrations/*.sql` — **88 fișiere SQL** numerotate (0073_scada_dispatch.sql … 0082_scada_minutes_template.sql etc.); aplicate la start de `backend/entrypoint.sh` (psql, tabel tracking creează dacă nu există — entrypoint.sh:22-40). Alembic în requirements DAR `migrations/versions/` NU conține niciun .py → **INFERRED: alembic neutilizat**. În plus, script-uri one-off `backend/migrate_*.py` (billing_cycle, cost_basis, email_creds, license_keys) + `init_database.py`.
- **Settings pattern (per modul, în DB)**: tabele settings — PortalSetting → `portal_settings` (models.py:124), VideoCallSettings → `video_call_settings` (models.py:474), AISettings → `ai_settings` (models.py:847), CaietSettings → `caiet_settings` (models.py:1230), AquaKeysSettings → `aquakeys_settings` (models.py:1924), ScadaCallSettings → `scada_call_settings` (models.py:2304). Serviciile citesc prin `get_settings()` per-serviciu (ai_service.py:46, caiet_service.py:52, scada_backup_service.py:40, video_call_service.py:27).
- **Secrets**: `backend/services/secret_store.py` — KV criptat **Postgres + Fernet** (secret_store.py:1-5; decizie confirmată W3: secret_store, NU env vars). Email: SMTP creds migrate din `backend/data/email_settings.json` în secret_store de `init_database.py:668-708` (blanking smtp_user/smtp_password la :708); `email_settings.json` **nu mai există** pe disk în backend/data/ (verificat ls).
- **NU se copiază (dată/secret în prod)**: `backend/data/**` (aquakeys/, email_templates/, legislation/ — corpus RAG, email_settings.json prin nume), `backend/uploads/**` (caiet_artifacts, caiet_templates, caiet_test, caiet_v2_templates), `backend/ai_docs/**` (manuale Aquatim JSON ×9), `backend/tasks/d406/**` (DBF/CDX contabilitate — date reale!), env-urile secrete cerute obligatoriu de docker-compose.yml: SECRET_KEY, AQUAKEYS_LICENSE_KEY_SECRET (:222-223), POSTGRES_PASSWORD, AZURE_CLIENT/SECRET, TERTI_SECRET_KEY (:232-234), ONLYOFFICE_JWT_SECRET.
## 5. Integrare AI

- **Provideri**: numai **Ollama** + **OpenAI-compatible** (endpoint `/api/chat` folosit și pt. ambele; „openai” apare doar ca helper streaming) — grep zero `openai`/`mistral`/`qwen` ca bibliotecă externă; `LLM`/`gpt` apar în comentarii.
- **Puncte de integrare (fișier:linie)**:

| Zonă | Fișier:linie | Detaliu |
|---|---|---|
| AI Assistant (chat portal) | services/ai_service.py:46,111 | `AIService.get_settings` din tabel `ai_settings` |
| — apel provider | services/ai_service.py:1166 | „Call the AI API based on connection type, with Docker host fallback” |
| — streaming | services/ai_service.py:1460 | yield token cu token; la eroare → „yield the error as a single token so the UI still updates” |
| — fallback parse | services/ai_service.py:1098-1115 | Regex fallback când `json.loads` eșuează pe răspunsul LLM |
| — fallback rezumat | services/ai_service.py:1661-1684 | Timeout 12s → template fall-back, iar la final fallback transcript |
| Caiet v1 streaming | services/caiet_service.py:489,1021,1058 | `/api/chat` + `_stream_openai` — „Stream from OpenAI-compatible API with word-by-word WebSocket updates” |
| Caiet v2 client Ollama | services/caiet_ollama_client.py (342 ln) + services/caiet_ollama_remote.py (232 ln) | zero-trust + injection defense; host resolution: CAIET_V2_OLLAMA_HOST → AISettings → host.docker.internal caiețe; host remote public respins (`assert_private_ollama_host`, :76-91) |
| Caiet v2 pipeline | services/caiet_v2_runner.py (2064 ln), caiet_agents_v2.py (20 agenți), caiet_rag_service.py (BM25) | FSM + agenți + RAG + asamblare DOCX |
| SCADA minutes/transcriere | tasks/scada_generate_minutes.py, tasks/scada_transcribe_call.py | LLM pt. minută + transcriere apel |

- **Streaming**: prin **WebSocket word-by-word** (nu SSE) — caiet_service.py:1058; token streaming în ai_service.py:1460.
- **Fallback**: pe tip de conexiune host (ai_service.py:1166); fallback regex JSON (:1098); fallback template timeout (:1661); fallback error-token (:1460); caiet v2: FSM cu stări partial/failed (caiet_orchestrator.py:5).
- **Env AI**: `OLLAMA_HOST`, `CAIET_V2_*` (OLLAMA_HOST, MODEL, CONCURRENCY, PUBLIC_BACKEND_URL, ENABLED) — docker-compose.yml:222-238.
## 6. Manifest de copiere către proiect nou (căi relative la rădăcina repo)

### 6.1 [VERBATIM] — pentru `rsync -R` (infrastructură generică; fără branding, fără date)

```
backend/database.py
backend/config.py
backend/models.py
backend/rate_limiter.py
backend/websocket_manager.py
backend/worker.py
backend/entrypoint.sh
backend/Dockerfile
backend/requirements.txt
backend/pytest.ini
backend/run_tests.sh
backend/migrations/  # 88 SQL schema; ATENȚIE: 0074_scada_timisoara.sql + seed-uri eventuale de verificat
backend/schemas/__init__.py
backend/services/secret_store.py
backend/services/auth_service.py
backend/services/ai_service.py
backend/services/notification_service.py
backend/services/asset_service.py
backend/services/theme_service.py
backend/services/audit_service.py
backend/services/retention_service.py
backend/services/data_export_service.py
backend/services/twofa_service.py
backend/services/twofa_store.py
backend/services/pdf_fonts.py
backend/services/gotenberg_client.py
backend/services/stirling_pdf_service.py
docker/  # turnserver.conf, redis entrypoints
```

### 6.2 [PLACEHOLDER] — copiat cu înlocuiri exacte

| Fișier | String de înlocuit | Înlocuitor |
|---|---|---|
| backend/main.py | `Aquatim` / `aquatim` (14 hits) | `{{ORG_NAME}}` / `{{ORG_SLUG}}` |
| backend/main.py | `webcon.aquatim.ro` (main.py:5012) | `{{PORTAL_HOST}}` |
| backend/services/email_service.py | `verify_ssl = False` + comentariu „server intern Aquatim” (email_service.py:42,54) | `verify_ssl = True` + `{{MAIL_SERVER}}` |
| backend/services/email_service.py | default SMTP host/sender din settings JSON | `{{MAIL_SERVER}}` / `{{MAIL_SENDER}}` |
| backend/services/aquakeys/* (11 module) | `AquaKeys` / `aquakeys` / `AQUAKEYS_LICENSE_KEY_SECRET` | `{{MODULE}}` / `{{MODULE}}` / `{{MODULE}}_LICENSE_KEY_SECRET` |
| backend/services/caiet_* (16 fișiere) | titluri/template „Caiet de Sarcini” + prompt-uri cu conținut Aquatim | `{{MODULE_CAIET}}` + revizuire conținut prompt |
| backend/services/scada_* (8) | denumiri profile/„Timișoara” etc. | `{{ORG_SLUG}}`, unitate `{{SCADA_UNIT}}` |
| backend/services/terti_sync_service.py | `TERTI_APP_URL`, `TERTI_SECRET_KEY` (config.py:78-80) | `{{TERTI_APP_URL}}`, `{{TERTI_SECRET_KEY}}` |
| backend/websocket_routes.py, backend/signaling_auth.py | referințe modul video/semnalizare | `{{MODULE_VIDEO}}` |
| backend/schemas/caiet_ast/* | nume modul caiet în export schema | `{{MODULE_CAIET}}` |
| backend/tasks/*.py (12 taskuri + __init__) | `aquatim` (8 hits în scada_generate_minutes.py) | `{{ORG_NAME}}`; module names |
| backend/caiet_v3/ (8 py + templates + tests_kit) | branding caiet v3 | `{{MODULE_CAIET}}` |
| docker-compose.yml | `itsm-*` (7 servicii), `aquatim` (1) | `{{APP_SLUG}}-backend`… + `{{ORG_SLUG}}` |
| .env.example | `aquatim` (1 hit) | `{{ORG_SLUG}}` |
| nginx.conf / nginx-https.conf / nginx-auto-ssl.conf | `SERVER_NAME`/domenii | `{{PORTAL_HOST}}` |
| backend/services/terti_sync_service.py | string-uri TERTI | `{{TERTI_*}}` |

### 6.3 [EXCLUS] — secrete / branding / date reale

```
backend/data/                      # email_settings.json (prin nume — credențiale), aquakeys/, email_templates/ (conținut Aquatim), legislation/ (corpus RAG)
backend/uploads/                   # caiet_artifacts, caiet_templates, caiet_test, caiet_v2_templates — artefacte/atestate reale
backend/ai_docs/                   # 9 manuale Aquatim (JSON) — branding + conținut intern
backend/assets_chat_pdf/           # assets Chat-PDF (task: NU include assets_*)
backend/assets_minuta/             # template minută Aquatim
backend/_old_v2_backup/            # backup v2 arhivat (task: NU include)
backend/.pytest_cache/             # cache
backend/__pycache__/ + services/__pycache__ + caiet_v3/__pycache__ + tasks/__pycache__ + schemas/__pycache__ + tests/__pycache__
backend/tasks/d406/                # CNPP.DBF/CDX, cont380, contab*, contab18 — date contabilitate reale (dbfread)
backend/seed_aquakeys_test_users.py # TEST cu date reale (task: NU include)
backend/aqadmin.jsx                # artefact temporar cu branding admin Aquatim
"Pasted Image 2"                   # fișier junk în backend/
backend/tests/                     # 205 py; 20+ fișiere cu 'aquatim' (integration: public_video, scada_minutes_aquatim, caiet v2…); date reale în tests/data + fixtures
backend/migrate_email_creds.py     # op pe credențiale SMTP reale
backend/migrate_billing_cycle.py, migrate_cost_basis.py, migrate_license_keys.py  # one-off pe date Prod
backend/init_admin_users.py, init_demo_data.py, create_admin.py, create_users_direct.py  # scriu users/demo în DB
backend/gen_terti_token.py, sync_all_tickets.py, sync_all_vendors.py, sync_test_db_schema.py, relocate_scada_files.py, assign_image.py  # one-off operare
backend/check_columns.py, check_db.py, check_docs.py, show_apps.py, show_users.py, show_vendors.py, fix_admin_dark_bg.py  # diag one-off
backend/add_access_count_migration.py  # migrare one-off
backend/test_serve.py, test_sync.py, test_upload.py  # ad-hoc test scripts
.env                               # NU se copiază niciodată (SECRET_KEY, AQUAKEYS_LICENSE_KEY_SECRET, POSTGRES_PASSWORD, AZURE_*, TERTI_SECRET_KEY, ONLYOFFICE_JWT_SECRET, UNSPLASH_ACCESS_KEY)
```

## 7. Numărare fișiere .py (reală, `find backend -name "*.py" | wc -l`)

- **TOTAL backend .py: 340** (rulare directă `find backend -name "*.py" | wc -l`).
- Din acestea, **6 fișiere sunt în `backend/_old_v2_backup/`** (backup arhivat al modulului caiet v2, exclus de la copiere) și **0** în `.pytest_cache` → cod real fără backup/cacheturi: **334**.
- Defalcare (dirijare os.walk, excluzând __pycache__/.pytest_cache/_old_v2_backup):

| Zonă | Nr .py | Zonă | Nr .py |
|---|---|---|---|
| backend/ (root) | 36 | backend/tests | 205 |
| backend/services | 66 (54 root + 12 aquakeys) | backend/scripts | 1 |
| backend/tasks | 13 | backend/schemas | 5 |
| backend/caiet_v3 | 8 | backend/migrations + ai_docs | 0 |
| backend/_old_v2_backup (exclus) | 6 | **SUMĂ (real)** | **340** |

- Totul este rezultatul unor rulări reale find/os.walk — nicio estimare.

## 8. KNOWN / INFERRED / UNKNOWN

- KNOWN: tot ce are `file:line` mai sus (extras direct din cod).
- KNOWN: 546 rute (543 standard + 3 WS + 1 api_route), 340 .py (334 fără _old_v2_backup), 54+11 servicii, 88 migrații SQL, entrypoint uvicorn main:app.
- INFERRED: alembic instalat dar neutilizat (0 fișiere în migrations/versions/) — migrațiile merg prin entrypoint.sh + SQL raw.
- VERIFICAT: 550 decoratori − 546 rute = 4 decoratori non-rută (enumerate în §2).
- UNKNOWN: conținutul integral al seed-urilor din migrațiile SQL (0074_scada_timisoara.sql nu a fost deschis integral) — se recomandă verificare înainte de rsync VERBATIM al migrations/.
- UNKNOWN: template-uri DOCX din backend/uploads/caiot templates etc. (exclude din copiere; NU analizate).

REPORT PATH: /home/user/.aris-work/genbase/reports/backend-map.md
