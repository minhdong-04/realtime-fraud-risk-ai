"use client";

import { useEffect, useRef, useState } from "react";
import { getWebSocketUrl } from "@/lib/api";

interface WsFraudEvent {
  type?: string;
  transaction_id?: string;
  risk_score?: number;
  risk_level?: string;
}

/** Kết nối WebSocket realtime qua Sec-WebSocket-Protocol, dừng retry khi lỗi 1008 và không ngắt khi đổi bộ lọc. */
export function useFraudCasesWebSocket(onNewCase: (evt: WsFraudEvent) => void): boolean {
  const [connected, setConnected] = useState(false);
  const onNewCaseRef = useRef(onNewCase);
  onNewCaseRef.current = onNewCase;

  useEffect(() => {
    if (typeof window === "undefined") return;
    const token = localStorage.getItem("sentinel_token");
    if (!token) return;

    let active = true;
    let ws: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;

    const resolveWsBase = () => {
      const configured = getWebSocketUrl();
      if (configured) return configured;
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      return `${proto}//${window.location.host}`;
    };

    const connect = () => {
      if (!active) return;
      const currentToken = localStorage.getItem("sentinel_token");
      if (!currentToken) return;
      ws = new WebSocket(`${resolveWsBase()}/ws/fraud-cases`, [`bearer.${currentToken}`]);
      ws.onopen = () => active && setConnected(true);
      ws.onclose = (evt) => {
        if (!active) return;
        setConnected(false);
        if (evt.code === 1008) return; // Dừng vòng lặp reconnect khi JWT hết hạn / bị từ chối
        retryTimer = setTimeout(connect, 4000);
      };
      ws.onmessage = (evt) => {
        try {
          const msg: WsFraudEvent = JSON.parse(evt.data);
          if (msg.type === "NEW_FRAUD_CASE") onNewCaseRef.current(msg);
        } catch {
          // Bỏ qua frame JSON lỗi định dạng
        }
      };
    };

    connect();
    return () => {
      active = false;
      if (retryTimer) clearTimeout(retryTimer);
      ws?.close();
    };
  }, []);

  return connected;
}
