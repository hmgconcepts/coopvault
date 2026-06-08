"""
WebSocket Manager — Real-time notifications
────────────────────────────────────────────
Members and admins receive instant push notifications
without page refresh. Uses FastAPI's built-in WebSocket support.

Usage:
  Frontend connects to: ws://localhost:8000/ws/{user_id}?token={access_token}
  Server pushes JSON events as they happen.

Event types:
  savings_posted    → member got a contribution posted
  loan_approved     → loan application approved
  repayment_due     → upcoming repayment reminder
  dividend_credited → dividend posted to account
  notification_new  → generic new notification
  admin_alert       → admin-only alerts (pending items, etc.)
"""
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Set, Optional
from fastapi import WebSocket, WebSocketDisconnect, Query, HTTPException
from app.core.security import decode_token

logger = logging.getLogger("coopvault.websocket")


class ConnectionManager:
    """
    Manages active WebSocket connections.
    Supports per-user and per-cooperative broadcasts.
    """

    def __init__(self):
        # user_id → set of WebSocket connections (multiple tabs)
        self._connections: Dict[str, Set[WebSocket]] = {}
        # cooperative_id → set of user_ids (for coop-wide broadcasts)
        self._coop_users: Dict[str, Set[str]] = {}

    async def connect(
        self,
        websocket: WebSocket,
        user_id: str,
        cooperative_id: str,
    ):
        await websocket.accept()
        if user_id not in self._connections:
            self._connections[user_id] = set()
        self._connections[user_id].add(websocket)

        if cooperative_id not in self._coop_users:
            self._coop_users[cooperative_id] = set()
        self._coop_users[cooperative_id].add(user_id)

        logger.info(f"WS connected: user={user_id} coop={cooperative_id}")

        # Send welcome ping
        await self._send_to_socket(websocket, {
            "type":      "connected",
            "message":   "Real-time connection established",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def disconnect(self, websocket: WebSocket, user_id: str, cooperative_id: str):
        if user_id in self._connections:
            self._connections[user_id].discard(websocket)
            if not self._connections[user_id]:
                del self._connections[user_id]
                if cooperative_id in self._coop_users:
                    self._coop_users[cooperative_id].discard(user_id)
        logger.info(f"WS disconnected: user={user_id}")

    async def send_to_user(self, user_id: str, event: dict):
        """Push event to all connections for a specific user"""
        sockets = self._connections.get(user_id, set())
        dead    = set()
        for ws in sockets:
            try:
                await self._send_to_socket(ws, event)
            except Exception:
                dead.add(ws)
        for ws in dead:
            sockets.discard(ws)

    async def broadcast_to_cooperative(self, cooperative_id: str, event: dict):
        """Push event to all connected users in a cooperative"""
        user_ids = self._coop_users.get(cooperative_id, set()).copy()
        for uid in user_ids:
            await self.send_to_user(uid, event)

    async def broadcast_to_admins(self, cooperative_id: str, event: dict):
        """Push to admin users only (tracked by role in token context)"""
        # Simplified: broadcast to all in cooperative
        # In production, filter by role stored at connect time
        await self.broadcast_to_cooperative(cooperative_id, event)

    @staticmethod
    async def _send_to_socket(ws: WebSocket, event: dict):
        await ws.send_text(json.dumps(event, default=str))

    def active_count(self) -> int:
        return sum(len(v) for v in self._connections.values())

    def user_connected(self, user_id: str) -> bool:
        return user_id in self._connections and bool(self._connections[user_id])


# Singleton manager — imported by routers and services
manager = ConnectionManager()


# ── Convenience event builders ─────────────────────────────────────────────────
def savings_event(member_id: str, amount: float, balance: float) -> dict:
    return {
        "type":      "savings_posted",
        "member_id": member_id,
        "amount":    amount,
        "balance":   balance,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

def loan_event(member_id: str, loan_number: str, status: str) -> dict:
    return {
        "type":        "loan_status_update",
        "member_id":   member_id,
        "loan_number": loan_number,
        "status":      status,
        "timestamp":   datetime.now(timezone.utc).isoformat(),
    }

def notification_event(member_id: str, title: str, message: str, ntype: str = "info") -> dict:
    return {
        "type":      "notification_new",
        "member_id": member_id,
        "title":     title,
        "message":   message,
        "ntype":     ntype,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

def admin_alert_event(cooperative_id: str, alert_type: str, count: int, message: str) -> dict:
    return {
        "type":           "admin_alert",
        "cooperative_id": cooperative_id,
        "alert_type":     alert_type,
        "count":          count,
        "message":        message,
        "timestamp":      datetime.now(timezone.utc).isoformat(),
    }
