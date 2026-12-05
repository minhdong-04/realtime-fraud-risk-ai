"use client";

import { useEffect, useState } from "react";
import { getWebSocketUrl } from "@/lib/api";

interface WsFraudEvent {
  type?: string;
  transaction_id?: string;
  risk_score?: number;
  risk_level?: string;
}

export function useFraudCasesWebSocket(onNewCase: (evt: WsFraudEvent) => void): boolean {
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const token = localStorage.getItem("sentinel_token");
    if (!token) return;

    let active = true;
    let ws: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      if (!active) return;
      ws = new WebSocket(`${getWebSocketUrl()}/ws/fraud-cases?token=${encodeURIComponent(token)}`);
      ws.onopen = () => active && setConnected(true);
      ws.onclose = () => {
        if (!active) return;
        setConnected(false);
        retryTimer = setTimeout(connect, 4000);
      };
      ws.onmessage = (evt) => {
        try {
          const msg: WsFraudEvent = JSON.parse(evt.data);
          if (msg.type === "NEW_FRAUD_CASE") onNewCase(msg);
        } catch {
          // Ignore malformed WS frame
        }
      };
    };

    connect();
    return () => {
      active = false;
      if (retryTimer) clearTimeout(retryTimer);
      ws?.close();
    };
  }, [onNewCase]);

  return connected;
}
