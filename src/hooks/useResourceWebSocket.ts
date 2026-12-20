import { useEffect, useRef, useState } from "react";
import {
  getStoredTokens,
  getWsBaseUrl,
  refreshSessionTokens,
} from "../services/api";
import type { WsEvent } from "../types/api";

export type WsConnectionStatus = "connected" | "reconnecting" | "disconnected";

interface UseResourceWebSocketOptions {
  organizationId: string | null;
  accessToken: string | null;
  onEvent: (event: WsEvent) => void;
}

const KEEPALIVE_INTERVAL_MS = 30_000;
const BASE_BACKOFF_MS = 1_000;
const MAX_BACKOFF_MS = 30_000;

export function useResourceWebSocket({
  organizationId,
  accessToken,
  onEvent,
}: UseResourceWebSocketOptions): WsConnectionStatus {
  const [status, setStatus] = useState<WsConnectionStatus>("disconnected");
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  // Garde la trace d'une tentative unique de refresh après 1008 pour cet établissement
  const refreshAttemptedFor1008Ref = useRef(false);
  const lastOrgIdRef = useRef<string | null>(null);

  useEffect(() => {
    if (lastOrgIdRef.current !== organizationId) {
      lastOrgIdRef.current = organizationId;
      refreshAttemptedFor1008Ref.current = false;
    }

    if (!organizationId || !accessToken) {
      setStatus("disconnected");
      return;
    }

    let isDisposed = false;
    let ws: WebSocket | null = null;
    let keepaliveTimer: number | null = null;
    let reconnectTimer: number | null = null;
    let attempt = 0;

    const clearTimers = () => {
      if (keepaliveTimer !== null) {
        window.clearInterval(keepaliveTimer);
        keepaliveTimer = null;
      }
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
    };

    const connect = (tokenToUse: string) => {
      if (isDisposed) return;
      clearTimers();

      const wsUrl = `${getWsBaseUrl()}/ws/${encodeURIComponent(
        organizationId
      )}?token=${encodeURIComponent(tokenToUse)}`;

      try {
        ws = new WebSocket(wsUrl);
      } catch {
        setStatus("reconnecting");
        scheduleReconnect(tokenToUse);
        return;
      }

      ws.onopen = () => {
        if (isDisposed) {
          ws?.close(1000, "Component unmounted");
          return;
        }
        attempt = 0;
        setStatus("connected");

        keepaliveTimer = window.setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send("ping");
          }
        }, KEEPALIVE_INTERVAL_MS);
      };

      ws.onmessage = (messageEvent) => {
        if (isDisposed || typeof messageEvent.data !== "string") return;
        let parsed: WsEvent;
        try {
          parsed = JSON.parse(messageEvent.data) as WsEvent;
        } catch {
          return;
        }

        if (parsed.type === "PONG") {
          return;
        }
        if (parsed.type === "CONNECTED") {
          // Handshake confirmé : réinitialise le garde-fou 1008 pour la prochaine expiration (15 min)
          refreshAttemptedFor1008Ref.current = false;
          setStatus("connected");
          return;
        }

        onEventRef.current(parsed);
      };

      ws.onerror = () => {
        // L'événement onclose gère la reconnexion et le code 1008
      };

      ws.onclose = (closeEvent) => {
        clearTimers();
        if (isDisposed) return;

        // Déconnexion normale/volontaire
        if (closeEvent.code === 1000) {
          setStatus("disconnected");
          return;
        }

        // Politique 1008 : JWT expiré (15 min) ou accès refusé
        if (closeEvent.code === 1008) {
          const { refreshToken } = getStoredTokens();
          if (!refreshAttemptedFor1008Ref.current && refreshToken) {
            refreshAttemptedFor1008Ref.current = true;
            setStatus("reconnecting");
            void refreshSessionTokens()
              .then((pair) => {
                if (isDisposed) return;
                // Si AuthContext ne démonte pas immédiatement l'effet, on relance directement
                connect(pair.access_token);
              })
              .catch(() => {
                if (!isDisposed) {
                  setStatus("disconnected");
                }
              });
            return;
          }

          // Second 1008 consécutif ou absence de refresh token : arrêt définitif
          setStatus("disconnected");
          return;
        }

        // Micro-coupure réseau : backoff exponentiel
        setStatus("reconnecting");
        scheduleReconnect(tokenToUse);
      };
    };

    const scheduleReconnect = (fallbackToken: string) => {
      if (isDisposed) return;
      const delay = Math.min(
        BASE_BACKOFF_MS * Math.pow(2, attempt),
        MAX_BACKOFF_MS
      );
      attempt += 1;

      reconnectTimer = window.setTimeout(() => {
        if (isDisposed) return;
        const { accessToken: latestAccess, refreshToken } = getStoredTokens();

        // Après un premier échec de reconnexion réseau, tente UNE rotation JWT si un refresh_token existe
        if (attempt >= 2 && !refreshAttemptedFor1008Ref.current && refreshToken) {
          refreshAttemptedFor1008Ref.current = true;
          void refreshSessionTokens()
            .then((pair) => {
              if (!isDisposed) {
                connect(pair.access_token);
              }
            })
            .catch(() => {
              if (!isDisposed) {
                setStatus("disconnected");
              }
            });
          return;
        }

        connect(latestAccess ?? fallbackToken);
      }, delay);
    };

    setStatus("reconnecting");
    connect(accessToken);

    return () => {
      isDisposed = true;
      clearTimers();
      if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
        ws.close(1000, "Cleanup");
      }
      ws = null;
    };
  }, [organizationId, accessToken]);

  return status;
}
