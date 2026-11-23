"""
WebSocket Manager pentru {{ORG_NAME}} Portal
Gestioneaza conexiuni WebSocket, rooms si broadcasting de evenimente.
Suporta Redis pub/sub pentru cross-worker broadcasting.
"""

from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict, List, Set, Optional
import json
import asyncio
from datetime import datetime
import logging
import os

logger = logging.getLogger(__name__)


def dedupe_preserve_order(keys) -> list:
    """Chei unice, ordinea originală păstrată (fără set — ordinea contează la teste)."""
    seen = set()
    return [k for k in keys if not (k in seen or seen.add(k))]


class ConnectionManager:
    """Gestioneaza conexiunile WebSocket active cu suport Redis pub/sub"""
    
    def __init__(self, max_connections: int = 1000):
        # user_id -> List[WebSocket] (mai multe socket-uri per user:
        # tab-uri, refresh, wake — niciun overwrite, nicio pierdere)
        self.active_connections: Dict[str, List[WebSocket]] = {}
        
        # room_id -> Set[user_id]
        # Exemplu: "ticket_123" -> {"user1", "user2"}
        self.rooms: Dict[str, Set[str]] = {}
        
        # user_id -> Set[room_id]
        # Track-uieste ce rooms a subscris fiecare user
        self.user_rooms: Dict[str, Set[str]] = {}

        # Task B (WS fix batch): alias-uri de identitate per conexiune.
        # Clientul se conectează pe cheia canonică (URL /ws/{key}, ex. email),
        # dar emitătorii pot trimite pe user.id (UUID) sau user.email — managerul
        # rezolvă aliasul → cheia canonică la send_personal_message/is_user_connected.
        # _aliases: alias → cheie canonică; _user_alias_keys: cheie canonică → aliasuri.
        self._aliases: Dict[str, str] = {}
        self._user_alias_keys: Dict[str, Set[str]] = {}
        self._aliases_lock = asyncio.Lock()
        
        # Maximum connections allowed
        self.max_connections = max_connections
        
        # Redis pub/sub (optional, pentru multi-worker)
        self._redis = None
        self._pubsub = None
        self._pubsub_task = None
        self._redis_available = False

        # Task E: client Redis SHARED pentru presence (lazy singleton).
        # redis-py ține conexiunile într-un pool intern cu reconnect automat —
        # un singur client pe proces, niciodată închis în helperi (aclose pe
        # clientul shared ar ucide pool-ul și ar recrea conexiuni per apel).
        self._presence_redis = None

    def _get_presence_redis(self):
        """Clientul Redis partajat pentru presence — lazy singleton (Task E).

        Prima apelare creează `aioredis.from_url(REDIS_URL, decode_responses=True)`
        și îl memoizează pe instanță; apelările următoare returnează același
        obiect. Fără lock — consistent cu init_redis (event loop single-thread;
        cel mai rău caz de concurență ar crea două pool-uri, ultimul câștigă).
        Eșec la creare → None + debug log; apelantii tratează ca „fără presence"
        (best-effort), iar următoarea apelare reîncearcă (client NU memorat).
        Redis-py se reconectează singur la nivel de pool — aici nu e nevoie de
        loop de reconnect; helperii NU apelează aclose() pe clientul shared.
        """
        if self._presence_redis is not None:
            return self._presence_redis
        try:
            import redis.asyncio as aioredis
            from config import settings as _ws_settings
            client = aioredis.from_url(_ws_settings.REDIS_URL,
                                       decode_responses=True)
            self._presence_redis = client
            return client
        except Exception as exc:  # noqa: BLE001 — presence e best-effort
            logger.debug("[WS] presence redis client unavailable: %s", exc)
            return None
    
    async def connect(self, websocket: WebSocket, user_id: str,
                      aliases: Optional[List[str]] = None) -> bool:
        """Accepta conexiune noua (multi-socket: se adauga la lista user-ului).

        `user_id` e cheia canonică de înregistrare (ceea ce a trimis clientul în
        URL-ul /ws/{key}); `aliases` sunt chei SUPLIMENTARE sub care emițătorii
        pot accesa aceleași socket-uri (ex. users.id UUID când URL-ul e email).
        Alias-urile nu creează intrări în active_connections — sunt doar
        redirected-uri de livrare și sunt ascunse din get_stats/is_user_connected.
        """
        total_sockets = sum(len(sockets) for sockets in self.active_connections.values())
        if total_sockets >= self.max_connections:
            logger.warning(f"[WS] Connection rejected - server at capacity ({self.max_connections})")
            await websocket.close(code=1008, reason="Server at capacity")
            return False
        
        await websocket.accept()
        first_socket = user_id not in self.active_connections
        if first_socket:
            self.active_connections[user_id] = []
            # rooms se reseteaza DOAR la primul socket al user-ului; socket-urile
            # ulterioare (tab-uri) pastreaza apartenenta la rooms deja stocata.
            self.user_rooms[user_id] = set()
        self.active_connections[user_id].append(websocket)
        # Task B: aliasuri curățate o singură dată (dedup + fără cheia canonică)
        # — la fel pentru directorul de aliasuri și pentru presence dual-write.
        clean_aliases = dedupe_preserve_order(
            [a for a in (aliases or []) if a and a != user_id])
        await self._connect_aliases(user_id, clean_aliases)
        logger.info(
            f"[WS] User {user_id} connected (socket {len(self.active_connections[user_id])}). "
            f"Users: {len(self.active_connections)}, sockets: {total_sockets + 1}"
        )
# (presence best-effort)
        # doar când e PRIMUL socket al user-ului (idempotent oricum). DUAL-WRITE
        # (Task B): cheie canonică + aliasuri (id/email), ca orice lookup
        # (KPI după admin_user_ref, resto după email) să vadă prezența live.
        try:
            await self._presence_on(user_id, first_socket,
                                    alias_keys=clean_aliases)
        except Exception as exc:  # noqa: BLE001
            logger.debug("[WS] presence write fail: %s", exc)
        return True
    
    async def _connect_aliases(self, user_id: str, aliases: Optional[List[str]]):
        """Înregistrează / înnoiește alias-urile cheii canonice (Task B).

        - Dedup + refuz alias identic cu cheia canonică.
        - Dacă alt user deținea deja un alias, acea cheie era canonică fără
          socket-uri (stale după cleanup) → recaptură (aliasurile user-ului
          deconectat sunt eliminate mai jos în _drop_alias).
        """
        async with self._aliases_lock:
            current = set(self._user_alias_keys.get(user_id, set()))
            wanted = {a for a in (aliases or []) if a and a != user_id}
            for alias in sorted(wanted - current):
                self._drop_alias_from_owner_locked(alias)
                self._aliases[alias] = user_id
                self._user_alias_keys.setdefault(user_id, set()).add(alias)
            for alias in current - wanted:
                self._aliases.pop(alias, None)
                self._user_alias_keys.get(user_id, set()).discard(alias)

    def _drop_alias_from_owner_locked(self, alias: str):
        """Scoate aliasul din _aliases + din setul owner-ului (lock deținut)."""
        owner = self._aliases.pop(alias, None)
        if owner is not None:
            keys = self._user_alias_keys.get(owner)
            if keys is not None:
                keys.discard(alias)
                if not keys:
                    self._user_alias_keys.pop(owner, None)

    def _drop_user_aliases(self, user_id: str):
        """La ultimul socket: toate aliasurile user-ului devin valabile."""
        for alias in list(self._user_alias_keys.get(user_id, set())):
            self._aliases.pop(alias, None)
        self._user_alias_keys.pop(user_id, None)

    def _canonical_for(self, key: str) -> Optional[str]:
        """Alias → cheie canonică dacă user-ul respectiv este conectat."""
        canonical = self._aliases.get(key)
        if canonical and canonical in self.active_connections:
            return canonical
        return None

    async def _presence_on(self, user_id: str, first: bool,
                           alias_keys: Optional[List[str]] = None):
        """Presence hset — best-effort, doar la primul socket (helper testabil).

        Scrie DUAL: cheia canonică + toate alias-urile primite la connect (ex.
        UUID-ul users.id lângă email), ca KPI (citește după admin_user_ref =
        UUID) și celelalte lookup-uri (email) să vadă același status live.
        """
        if not first:
            return
        import time as _time
        keys = dedupe_preserve_order([user_id, *(alias_keys or [])])
        r = self._get_presence_redis()
        if r is None:
            return  # Redis indisponibil — presence e best-effort (Task E)
        pipe = r.pipeline(transaction=False)
        value = f"{_time.time():.0f}|online"
        for key in keys:
            pipe.hset("{{MODULE_ALT}}:presence", key, value)
        await pipe.execute()

    async def _presence_off_if_last(self, user_id: str,
                                    alias_keys: Optional[List[str]] = None):
        """Presence hdel la ULTIMUL socket — best-effort (helper testabil).

        Șterge DUAL: cheia canonică + alias-urile (id/email), ca nicio
        interpretare offline-stale să rămână în hash după ultimul socket.
        """
        keys = dedupe_preserve_order([user_id, *(alias_keys or [])])
        r = self._get_presence_redis()
        if r is None:
            return  # Redis indisponibil — presence e best-effort (Task E)
        pipe = r.pipeline(transaction=False)
        for key in keys:
            pipe.hdel("{{MODULE_ALT}}:presence", key)
        await pipe.execute()

    async def touch_presence(self, user_id: str,
                             alias_keys: Optional[List[str]] = None):
        """Task D: heartbeat-ul ping → presence `f"{now}|online"` pe DUAL chei.

        Semantica „ocupat": dacă valoarea curentă din hash spune `*|ocupat`
        (user în apel), NU rescriem — apelul rămâne „În apel" în KPI până se
        termină apelul (source-of-truth e CallSession, dar nu stricăm hash-ul).
        hget direct pe clientul shared, hset în pipeline buffered (comenzile
        pipeline se execută doar la execute(), nu pot condiționa între ele).
        """
        import time as _time
        keys = dedupe_preserve_order([user_id, *(alias_keys or [])])
        if not keys:
            return
        r = self._get_presence_redis()
        if r is None:
            return  # Redis indisponibil — presence e best-effort (Task E)
        current = await r.hget("{{MODULE_ALT}}:presence", keys[0])
        if not str(current).endswith("|ocupat"):
            pipe = r.pipeline(transaction=False)
            value = f"{_time.time():.0f}|online"
            for key in keys:
                pipe.hset("{{MODULE_ALT}}:presence", key, value)
            await pipe.execute()

    def _remove_socket(self, user_id: str, websocket=None) -> bool:
        """Scoate UN socket al user-ului; True dacă user-ul a rămas conectat.

        websocket=None (call-site-uri legacy) → scoate user-ul complet.
        """
        sockets = self.active_connections.get(user_id)
        if not sockets:
            return False
        if websocket is not None:
            try:
                sockets.remove(websocket)
            except ValueError:
                pass  # socket deja eliminat (dublu disconnect / send-fail)
        else:
            sockets.clear()
        if not sockets:
            del self.active_connections[user_id]
            return False
        return True
    
    def _full_cleanup(self, user_id: str):
        """Scoate user-ul din toate rooms + user_rooms (la ultimul socket)."""
        if user_id in self.user_rooms:
            for room_id in self.user_rooms[user_id]:
                if room_id in self.rooms:
                    self.rooms[room_id].discard(user_id)
                    # Cleanup empty rooms
                    if not self.rooms[room_id]:
                        del self.rooms[room_id]
            del self.user_rooms[user_id]
    
    def disconnect(self, user_id: str, websocket=None):
        """Scoate UN socket (websocket dat) sau user-ul complet (websocket=None).

        Dacă mai există alte socket-uri pentru user → rooms și presence rămân;
        dacă era ULTIMUL socket → cleanup complet + presence hdel (best-effort).
        disconnect() rămâne sync; presence-off async e programat pe loop.
        """
        still_connected = self._remove_socket(user_id, websocket)
        if still_connected:
            logger.info(
                f"[WS] One socket of user {user_id} disconnected. "
                f"Remaining sockets: {len(self.active_connections.get(user_id, []))}"
            )
            return
        # Ultimul socket (sau user necunoscut) → cleanup complet.
        self._full_cleanup(user_id)
        # Task B: aliasurile (cheile presence duale) se capturează ÎNAINTE de
        # drop — helperul de presence-off le primește să hdel-eze id+email.
        alias_keys = list(self._user_alias_keys.get(user_id, ()))
        # Aliasurile user-ului deconectat devin valabile (un următor /ws/{alias}
        # își poate recupera cheia canonică). Fără lock aici — single-thread
        # event loop; _connect_aliases mută aliasuri doar în handler-ul acelui.
        self._drop_user_aliases(user_id)
        logger.info(f"[WS] User {user_id} disconnected. Remaining users: {len(self.active_connections)}")
# (presence best-effort)
        # programăm helperul async pe event loop, fire-and-forget; helperul
        # real e async, iar sub-testele monkeypatch-uite sunt așteptate direct.
        try:
            _t = self._presence_off_if_last(user_id, alias_keys)
        except Exception as exc:  # noqa: BLE001 — helperul e best-effort
            logger.debug("[WS] presence delete fail: %s", exc)
        else:
            if asyncio.iscoroutine(_t):
                try:
                    _loop = asyncio.get_running_loop()
                    _loop.create_task(_t)
                except RuntimeError:
                    # Fără event loop (thread sync / teste) — best-effort skip.
                    _t.close()
                    logger.debug("[WS] presence delete skipped: no running event loop")
    
    async def send_personal_message(self, message: dict, user_id: str):
        """Trimite mesaj catre TOATE socket-urile user-ului.

        `user_id` poate fi cheia canonică (URL /ws/{key}) sau un alias al ei
        (ex. UUID-ul users.id când clientul s-a conectat pe email) — Task B.
        """
        logger.info(f"[WS] send_personal_message called for user_id: {user_id}, type: {message.get('type')}")
        logger.info(f"[WS] Active connections: {sum(len(s) for s in self.active_connections.values())} sockets for {len(self.active_connections)} users")
        
        sockets = self.active_connections.get(user_id)
        canonical = None
        if not sockets:
            canonical = self._canonical_for(user_id)
            if canonical:
                logger.info(f"[WS] Resolving alias '{user_id}' -> '{canonical}'")
                sockets = self.active_connections.get(canonical)
        
        if not sockets:
            logger.warning(f"[WS] ✗ User {user_id} NOT found in active connections!")
            return
        
        for websocket in list(sockets):
            try:
                await websocket.send_json(message)
                logger.info(f"[WS] ✔ Successfully sent {message.get('type')} to {user_id}")
            except Exception as e:
                logger.error(f"[WS] Error sending to {user_id}: {e}")
                # Socket mort → îl scoatem DOAR pe el (nu pe restul socket-urilor);
                # dacă era ultimul → cleanup complet + presence off.
                self.disconnect(canonical or user_id, websocket=websocket)
    
    async def broadcast(self, message: dict, exclude: Optional[List[str]] = None):
        """Trimite mesaj catre toti userii conectati (exceptand cei din exclude) + Redis pub/sub"""
        exclude = exclude or []
        
        # Local broadcast
        await self._local_broadcast(message, exclude)
        
        # Redis pub/sub pentru alte workers
        await self._publish_to_redis({
            "action": "broadcast",
            "payload": message,
            "exclude": exclude
        })
        
        logger.debug(f"[WS] Broadcasted {message.get('type')} (redis={self._redis_available})")
    
    async def send_to_room(self, room_id: str, message: dict):
        """Trimite mesaj catre toti membrii unui room + Redis pub/sub"""
        # Verifica daca exista membri in room
        members = self.rooms.get(room_id, set())
        logger.info(f"[WS] send_to_room '{room_id}': {message.get('type')} to {len(members)} members")

        # Local send
        await self._local_send_to_room(room_id, message)

        # Redis pub/sub pentru alte workers
        await self._publish_to_redis({
            "action": "send_to_room",
            "room_id": room_id,
            "payload": message
        })

        logger.debug(f"[WS] Sent to room {room_id}: {message.get('type')} (redis={self._redis_available})")
    
    async def _send_safe(self, websocket: WebSocket, message: dict, user_id: str, dead_sockets: list):
        """Helper pentru a trimite mesaj cu error handling"""
        try:
            await websocket.send_json(message)
        except WebSocketDisconnect:
            dead_sockets.append((user_id, websocket))
        except Exception as e:
            logger.error(f"[WS] Error sending to {user_id}: {e}")
            dead_sockets.append((user_id, websocket))
    
    def join_room(self, user_id: str, room_id: str):
        """Adauga user intr-un room"""
        if room_id not in self.rooms:
            self.rooms[room_id] = set()

        self.rooms[room_id].add(user_id)

        if user_id in self.user_rooms:
            self.user_rooms[user_id].add(room_id)

        members_count = len(self.rooms[room_id])
        logger.info(f"[WS] User '{user_id}' joined room '{room_id}' (total members: {members_count})")
    
    def leave_room(self, user_id: str, room_id: str):
        """Scoate user dintr-un room"""
        if room_id in self.rooms:
            self.rooms[room_id].discard(user_id)
            # Cleanup empty rooms
            if not self.rooms[room_id]:
                del self.rooms[room_id]
        
        if user_id in self.user_rooms:
            self.user_rooms[user_id].discard(room_id)
        
        logger.debug(f"[WS] User {user_id} left room {room_id}")
    
    def get_room_members(self, room_id: str) -> Set[str]:
        """Returneaza lista de user_id din room"""
        return self.rooms.get(room_id, set())
    
    def is_user_connected(self, user_id: str) -> bool:
        """Verifica daca un user este conectat (cheie canonică sau alias)."""
        if user_id in self.active_connections:
            return True
        return self._canonical_for(user_id) is not None
    
    async def send_to_user(self, user_id: str, message: dict):
        """Alias pentru send_personal_message - trimite mesaj catre un user"""
        await self.send_personal_message(message, user_id)
    
    def get_stats(self) -> dict:
        """Statistici despre conexiuni. Aliasurile (Task B) NU se expun —
        rămân un detaliu intern de livrare; `connected_users` arată doar
        cheile canonice."""
        total_sockets = sum(len(sockets) for sockets in self.active_connections.values())
        return {
            "active_connections": total_sockets,
            "sockets": total_sockets,
            "users": len(self.active_connections),
            "total_rooms": len(self.rooms),
            "max_connections": self.max_connections,
            "connected_users": list(self.active_connections.keys()),
            "rooms": {
                room_id: list(users) 
                for room_id, users in self.rooms.items()
            },
            "redis_available": self._redis_available
        }
    
    # ==================== Redis Pub/Sub (Optional) ====================
    
    async def init_redis(self):
        """Initializeaza conexiunea Redis pentru pub/sub cross-worker"""
        try:
            import redis.asyncio as aioredis
            redis_url = os.environ.get("REDIS_URL", "redis://redis:6379/0")
            self._redis = aioredis.from_url(redis_url)
            
            # Test connection
            await self._redis.ping()
            self._redis_available = True
            
            # Start pub/sub listener
            self._pubsub = self._redis.pubsub()
            await self._pubsub.subscribe("ws_broadcast")
            self._pubsub_task = asyncio.create_task(self._redis_listener())
            
            logger.info("[WS] Redis pub/sub initialized successfully")
        except Exception as e:
            logger.warning(f"[WS] Redis pub/sub not available (not critical): {e}")
            self._redis_available = False
    
    async def _redis_listener(self):
        """Asculta mesaje de la Redis pub/sub si le distribuie local"""
        try:
            async for message in self._pubsub.listen():
                if message["type"] == "message":
                    try:
                        data = json.loads(message["data"])
                        action = data.get("action")
                        
                        if action == "send_to_room":
                            room_id = data.get("room_id")
                            payload = data.get("payload")
                            source = data.get("source")
                            
                            # Evita re-broadcasting propriile mesaje
                            if source == id(self):
                                continue
                            
                            # Distribuie local (fara Redis re-publish)
                            await self._local_send_to_room(room_id, payload)
                        
                        elif action == "send_personal":
                            user_id = data.get("user_id")
                            payload = data.get("payload")
                            source = data.get("source")
                            
                            if source == id(self):
                                continue
                            
                            await self.send_personal_message(payload, user_id)
                        
                        elif action == "broadcast":
                            payload = data.get("payload")
                            exclude = data.get("exclude", [])
                            source = data.get("source")
                            
                            if source == id(self):
                                continue
                            
                            await self._local_broadcast(payload, exclude)
                            
                    except json.JSONDecodeError:
                        logger.error("[WS] Invalid JSON from Redis pub/sub")
                    except Exception as e:
                        logger.error(f"[WS] Error processing Redis message: {e}")
        except asyncio.CancelledError:
            logger.info("[WS] Redis listener cancelled")
        except Exception as e:
            logger.error(f"[WS] Redis listener error: {e}")
    
    async def _publish_to_redis(self, data: dict):
        """Publica mesaj pe Redis channel"""
        if self._redis_available and self._redis:
            try:
                data["source"] = id(self)
                await self._redis.publish("ws_broadcast", json.dumps(data, default=str))
            except Exception as e:
                logger.error(f"[WS] Redis publish error: {e}")
    
    async def _local_send_to_room(self, room_id: str, message: dict):
        """Trimite mesaj catre room fara Redis (doar local)"""
        if room_id not in self.rooms:
            logger.warning(f"[WS] Room '{room_id}' does not exist or has no members")
            return

        members = list(self.rooms[room_id])
        logger.info(f"[WS] _local_send_to_room '{room_id}': sending {message.get('type')} to {len(members)} users: {members}")

        tasks = []
        dead_sockets = []

        for user_id in members:
            sockets = self.active_connections.get(user_id)
            if sockets:
                for ws in list(sockets):
                    tasks.append(self._send_safe(ws, message, user_id, dead_sockets))
            else:
                logger.warning(f"[WS] User {user_id} in room {room_id} but not in active_connections")

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        for user_id, ws in dead_sockets:
            self.disconnect(user_id, websocket=ws)
    
    async def _local_broadcast(self, message: dict, exclude: Optional[List[str]] = None):
        """Broadcast local fara Redis"""
        exclude = exclude or []
        tasks = []
        dead_sockets = []
        
        for user_id, sockets in list(self.active_connections.items()):
            if user_id not in exclude:
                for ws in list(sockets):
                    tasks.append(self._send_safe(ws, message, user_id, dead_sockets))
        
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        
        for user_id, ws in dead_sockets:
            self.disconnect(user_id, websocket=ws)
    
    async def cleanup(self):
        """Cleanup Redis connections"""
        if self._pubsub_task:
            self._pubsub_task.cancel()
        if self._pubsub:
            await self._pubsub.unsubscribe("ws_broadcast")
        if self._redis:
            await self._redis.close()
        logger.info("[WS] Redis pub/sub cleaned up")


# Singleton instance
websocket_manager = ConnectionManager()
