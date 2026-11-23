from typing import List, Optional
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from models import Notification, User
from datetime import datetime, timezone
import uuid
import asyncio
import logging

logger = logging.getLogger(__name__)

# WebSocket import
from websocket_manager import websocket_manager

# Email import
from services.email_service import send_email_notification

class NotificationService:
    """Communications - Email & In-App Notifications"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def sendEmail(self, to: str, subject: str, body: str) -> None:
        """Trimite email (placeholder pentru integrare SMTP/SendGrid)"""
        # In productie, aici se integreaza cu un serviciu de email
        # Pentru acum, doar logam
        print(f"[EMAIL] To: {to}, Subject: {subject}")
        print(f"[EMAIL] Body: {body}")
        
        # Optional: salveaza in queue pentru procesare asincrona
        # await self.redis_client.lpush('email_queue', json.dumps({
        #     'to': to,
        #     'subject': subject,
        #     'body': body
        # }))
    
    async def sendInAppAlert(self, user_id: str, message: str, title: str = "Notificare", 
                            notification_type: str = "info", ticket_id: str = None, 
                            form_id: str = None, application_id: str = None,
                            skip_email: bool = False) -> Notification:
        """Trimite alerta in aplicatie"""
        
        # Convert email to user ID if needed
        actual_user_id = user_id
        if user_id and '@' in user_id:
            # user_id is actually an email, find the real user ID
            result = await self.db.execute(
                select(User).where(User.email == user_id)
            )
            user = result.scalar_one_or_none()
            if user:
                actual_user_id = user.id
            else:
                # User not found, skip notification
                print(f"[NOTIFICATION] User not found for email: {user_id}")
                return None
        
        notification = Notification(
            id=str(uuid.uuid4()),
            user_id=actual_user_id,
            title=title,
            message=message,
            type=notification_type,
            ticket_id=ticket_id,
            form_id=form_id,
            application_id=application_id,
            read=False
        )
        
        self.db.add(notification)
        await self.db.commit()
        await self.db.refresh(notification)
        
        # WebSocket: Trimite notificare in timp real catre utilizator
        # IMPORTANT: Foloseste email-ul original pentru WebSocket deoarece
        # frontend-ul se conecteaza cu email-ul ca identifier
        ws_user_id = user_id if '@' in str(user_id) else actual_user_id
        await websocket_manager.send_personal_message({
            "type": "notification.new",
            "notification": {
                "id": notification.id,
                "title": notification.title,
                "message": notification.message,
                "type": notification.type,
                "ticket_id": notification.ticket_id,
                "form_id": notification.form_id,
                "application_id": notification.application_id,
                "created_date": notification.created_date.isoformat() if notification.created_date else None
            },
            "timestamp": datetime.utcnow().isoformat()
        }, ws_user_id)
        
        # Email: Trimite notificare pe email daca e activat pentru acest user
        if not skip_email:
            try:
                # Obtine email-ul userului
                user_email = user_id if '@' in str(user_id) else None
                if not user_email:
                    user_obj = await self._getUserById(actual_user_id)
                    user_email = user_obj.email if user_obj else None
                
                if user_email:
                    await send_email_notification(
                        to_email=user_email,
                        title=title,
                        message=message,
                        ticket_id=ticket_id,
                        notification_type=notification_type,
                        db=self.db
                    )
            except Exception as e:
                # Nu oprim fluxul daca trimiterea emailului esueaza
                logger.error(f"[EMAIL] Eroare la trimitere email notificare: {e}", exc_info=True)
        
        return notification
    
    async def _resolveUserId(self, user_id_or_email: str) -> Optional[str]:
        """Convert email to user ID if needed"""
        if not user_id_or_email:
            return None
        if '@' in user_id_or_email:
            # It's an email, find the user ID
            result = await self.db.execute(
                select(User).where(User.email == user_id_or_email)
            )
            user = result.scalar_one_or_none()
            return user.id if user else None
        return user_id_or_email
    
    async def getUnreadNotifications(self, user_id: str) -> List[Notification]:
        """Obtine notificarile necitite ale unui utilizator"""
        actual_user_id = await self._resolveUserId(user_id)
        if not actual_user_id:
            return []
        result = await self.db.execute(
            select(Notification).where(
                and_(
                    Notification.user_id == actual_user_id,
                    Notification.read == False
                )
            ).order_by(Notification.created_date.desc())
        )
        return result.scalars().all()
    
    async def getAllNotifications(self, user_id: str, limit: int = 50) -> List[Notification]:
        """Obtine toate notificarile unui utilizator"""
        actual_user_id = await self._resolveUserId(user_id)
        if not actual_user_id:
            return []
        result = await self.db.execute(
            select(Notification)
            .where(Notification.user_id == actual_user_id)
            .order_by(Notification.created_date.desc())
            .limit(limit)
        )
        return result.scalars().all()
    
    async def markAsRead(self, notification_id: str) -> None:
        """Marcheaza o notificare ca citita"""
        notification = await self._getNotificationById(notification_id)
        if notification:
            notification.read = True
            await self.db.commit()
    
    async def markAllAsRead(self, user_id: str) -> None:
        """Marcheaza toate notificarile unui utilizator ca citite"""
        notifications = await self.getUnreadNotifications(user_id)
        for notification in notifications:
            notification.read = True
        await self.db.commit()
    
    async def subscribeToTicket(self, user_id: str, ticket_id: str) -> None:
        """Aboneaza un utilizator la notificari pentru un tichet"""
        # In productie, aici s-ar salva subscriptia intr-o tabela separata
        # Pentru simplificare, trimitem o notificare de confirmare
        await self.sendInAppAlert(
            user_id,
            f"Ai fost abonat la actualizari pentru tichetul #{ticket_id}",
            "Abonare confirmata",
            "success",
            ticket_id
        )
    
    async def notifyTicketCreated(self, ticket_id: str, requester_id: str, assigned_agent_id: str = None) -> None:
        """Notifica crearea unui tichet"""
        # Notify requester
        await self.sendInAppAlert(
            requester_id,
            f"Tichetul #{ticket_id} a fost creat cu succes.",
            "Tichet creat",
            "success",
            ticket_id
        )
        
        # Notify assigned agent if exists
        if assigned_agent_id:
            await self.sendInAppAlert(
                assigned_agent_id,
                f"Ai fost asignat la tichetul #{ticket_id}",
                "Tichet nou asignat",
                "info",
                ticket_id
            )
    
    async def notifyTicketUpdated(self, ticket_id: str, user_id: str, update_message: str) -> None:
        """Notifica actualizarea unui tichet"""
        await self.sendInAppAlert(
            user_id,
            update_message,
            f"Tichet #{ticket_id} actualizat",
            "info",
            ticket_id
        )
    
    async def notifyTicketResolved(self, ticket_id: str, requester_id: str) -> None:
        """Notifica rezolvarea unui tichet"""
        await self.sendInAppAlert(
            requester_id,
            f"Tichetul #{ticket_id} a fost rezolvat. Te rugam sa confirmi sau sa redeschizi daca problema persista.",
            "Tichet rezolvat",
            "success",
            ticket_id
        )
    
    async def notifySLABreach(self, ticket_id: str, assigned_agent_id: str) -> None:
        """Notifica incalcarea SLA"""
        if assigned_agent_id:
            await self.sendInAppAlert(
                assigned_agent_id,
                f"ALERTA: Tichetul #{ticket_id} a depasit SLA-ul!",
                "Incalcare SLA",
                "error",
                ticket_id
            )
    
    async def deleteNotification(self, notification_id: str) -> None:
        """Sterge o notificare"""
        notification = await self._getNotificationById(notification_id)
        if notification:
            await self.db.delete(notification)
            await self.db.commit()
    
    async def notifyNewForm(self, form_title: str, form_type: str, form_id: str, 
                           application_id: str, application_name: str, creator_email: str) -> None:
        """Notifica toti utilizatorii platformei ca a fost creat un formular nou"""
        type_labels = {
            'questionnaire': 'Chestionar',
            'table': 'Tabel',
            'info': 'Informativ'
        }
        form_label = type_labels.get(form_type, form_type)
        
        # Get all active users
        try:
            result = await self.db.execute(
                select(User).where(User.is_active == True)
            )
            all_users = result.scalars().all()
        except Exception as e:
            print(f"[NOTIFICATION] Error fetching users: {e}")
            return
        
        notified_count = 0
        for user in all_users:
            # Skip the creator
            if user.email == creator_email:
                continue
            try:
                await self.sendInAppAlert(
                    user_id=user.email,
                    message=f"{form_label} nou in {application_name}: \"{form_title}\". Click pentru a participa.",
                    title=f"📋 Formular nou: {form_title}",
                    notification_type="info",
                    form_id=form_id,
                    application_id=application_id
                )
                notified_count += 1
            except Exception as e:
                print(f"[NOTIFICATION] Error notifying user {user.email}: {e}")
                # Rollback the failed transaction so the session is reusable
                try:
                    await self.db.rollback()
                except Exception:
                    pass
        
        print(f"[NOTIFICATION] Form notifications sent to {notified_count} users")

    # ==================== Fan-out în fundal (create-form non-blocking) ====================
    # ROOT-CAUSE FIX 2026-10-21: POST /api/forms dura ~23 s pentru 130 utilizatori
    # pentru că notifyNewForm rula sincron în handler (commit + WS + SMTP per user,
    # măsurat ~0,2 s/user pe SMTP). Butonul „Se creeaza..." rămânea agățat până la
    # terminarea fan-out-ului, deși formularul era deja creat. Fan-out-ul rulează
    # acum fire-and-forget, cu SESIUNIE DB PROPRIE (requestul original se închide
    # imediat după răspuns — nu i se pot atâța task-uri la session-ul lui).

    # C1 (hardening aprobat): fiecare trimitere WS are timeout — un socket TCP
    # blocat (client care nu citește) nu mai poate ține task-ul pe veci.
    _WS_SEND_TIMEOUT_S = 5.0
    # C2: email-urile din fan-out pleacă paralel, dar limitate — nu deschidem
    # 130 de socket-uri SMTP simultan către același server.
    _EMAIL_CONCURRENCY = 8

    @classmethod
    async def _send_ws_with_timeout_safe(cls, payload: dict, ws_user_id: str) -> None:
        """WS best-effort cu timeout (C1) — metoda care NU trebuie să arunce."""
        try:
            await asyncio.wait_for(
                websocket_manager.send_personal_message(payload, ws_user_id),
                timeout=cls._WS_SEND_TIMEOUT_S,
            )
        except Exception as exc:  # noqa: BLE001 — WS e best-effort
            logger.warning("[NOTIFICATION] WS send to %s failed: %s", ws_user_id, exc)

    @classmethod
    async def dispatchNewFormNotifications(
        cls, form_id: str, form_title: str, form_type: str,
        application_id: str, application_name: str, creator_email: str,
    ) -> int:
        """Fan-out complet pentru „formular nou", cu resurse proprii.

        Rulează în task fundal (apelat via asyncio.create_task din endpoint):
        - sesiune DB proprie (AsyncSessionLocal) — rollback pe eșec, reutilizabilă;
        - notificările in-app se inserează ÎNTR-UN SINGUR commit (batch);
        - WebSocket cu timeout per send; email-urile paralel (max 8) în thread.
        Returnează numărul de notificări create (doar pentru log).
        """
        from database import AsyncSessionLocal
        from services.email_service import send_email_notification

        type_labels = {
            'questionnaire': 'Chestionar',
            'table': 'Tabel',
            'info': 'Informativ'
        }
        form_label = type_labels.get(form_type, form_type)
        message = f"{form_label} nou in {application_name}: \"{form_title}\". Click pentru a participa."
        title = f"📋 Formular nou: {form_title}"

        # Buton „Deschide formularul" în email: acelasi URL ca share-email
        # (app_base_url din email_settings, cu fallback FRONTEND_URL/env).
        # _coerce_base_url blochează valori invalide (ex. adresa de email
        # scrisă din greșeală în loc de URL) — link doar când baza e validă.
        from services.email_service import get_frontend_url, _coerce_base_url
        _base = _coerce_base_url(get_frontend_url())
        form_url = (
            f"{_base}/AppWorkspace"
            f"?appId={application_id}&tab=forms&formId={form_id}"
        ) if _base else ""
        email_link_label = "Deschide formularul"

        notified_count = 0
        email_targets: List[dict] = []

        try:
            async with AsyncSessionLocal() as db:
                # 1) destinatari: toți utilizatorii activi, minus creatorul
                result = await db.execute(select(User).where(User.is_active == True))  # noqa: E712
                all_users = result.scalars().all()

                # 2) un singur INSERT batch + UN SINGUR commit pentru toți
                notifications = []
                for user in all_users:
                    if user.email == creator_email:
                        continue
                    notifications.append(Notification(
                        id=str(uuid.uuid4()),
                        user_id=user.id,
                        title=title,
                        message=message,
                        type="info",
                        ticket_id=None,
                        form_id=form_id,
                        application_id=application_id,
                        read=False,
                    ))
                    email_targets.append({"id": user.id, "email": user.email})

                if notifications:
                    db.add_all(notifications)
                    await db.commit()

                    # 3) WebSocket fire-and-forget (fără DB; doar livrare)
                    ws_payload = {
                        "type": "notification.new",
                        "notification": {
                            "id": notifications[0].id,
                            "title": title,
                            "message": message,
                            "type": "info",
                            "ticket_id": None,
                            "form_id": form_id,
                            "application_id": application_id,
                            "created_date": None,
                        },
                    }
                    # C1: trimitere paralelă cu timeout per socket — un client
                    # blocat nu mai poate ține task-ul de fundal pe veci.
                    await asyncio.gather(*[
                        cls._send_ws_with_timeout_safe(ws_payload, u["email"])
                        for u in email_targets
                    ], return_exceptions=True)

                    notified_count = len(notifications)
        except Exception as exc:  # noqa: BLE001 — fan-out-ul nu afectează niciodată API-ul
            logger.error("[NOTIFICATION] Form fan-out failed for form %s: %s", form_id, exc)
            return notified_count

        # 4) email-uri: PARALEL, limitate (C2), sesiune DB SEPARATĂ per mail.
        #    Se rulează DUPĂ commit — eșecurile nu ating notificările deja create.
        if email_targets:
            sem = asyncio.Semaphore(cls._EMAIL_CONCURRENCY)

            async def _send_one(target: dict) -> None:
                async with sem:
                    try:
                        async with AsyncSessionLocal() as edb:
                            await send_email_notification(
                                to_email=target["email"],
                                title=title,
                                message=message,
                                ticket_id=None,
                                notification_type="info",
                                db=edb,
                                link_url=form_url or None,
                                link_label=email_link_label if form_url else None,
                            )
                    except Exception as exc:  # noqa: BLE001
                        logger.warning("[NOTIFICATION] email -> %s failed: %s",
                                       target["email"], exc)

            await asyncio.gather(*[_send_one(t) for t in email_targets],
                                 return_exceptions=True)
            logger.info("[NOTIFICATION] Form fan-out for %s: %d in-app, %d e-mails",
                        form_id, notified_count, len(email_targets))

        return notified_count
    
    # Helper methods
    async def _getNotificationById(self, notification_id: str) -> Optional[Notification]:
        """Obtine notificare dupa ID"""
        result = await self.db.execute(
            select(Notification).where(Notification.id == notification_id)
        )
        return result.scalar_one_or_none()
    
    async def _getUserById(self, user_id: str) -> Optional[User]:
        """Obtine utilizator dupa ID"""
        result = await self.db.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()
