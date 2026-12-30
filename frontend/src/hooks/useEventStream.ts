import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { RunLogEntry } from "@/types/api";

export interface StreamEvent {
  event_id: number;
  type: string;
  timestamp: string;
  payload: Record<string, unknown>;
}

export function useEventStream() {
  const queryClient = useQueryClient();
  const [connected, setConnected] = useState(false);
  const [currentNode, setCurrentNode] = useState<string | null>(null);
  const [liveLogs, setLiveLogs] = useState<RunLogEntry[]>([]);
  const lastEventIdRef = useRef<number | null>(null);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let pingTimer: number | null = null;
    let disposed = false;

    const connect = () => {
      if (disposed) return;
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const afterParam =
        lastEventIdRef.current !== null ? `?after_id=${lastEventIdRef.current}` : "";
      ws = new WebSocket(`${proto}//${window.location.host}/ws/events${afterParam}`);

      ws.onopen = () => {
        setConnected(true);
        pingTimer = window.setInterval(() => {
          if (ws?.readyState === WebSocket.OPEN) {
            ws.send("ping");
          }
        }, 25000);
      };

      ws.onmessage = (evt) => {
        try {
          const data = JSON.parse(evt.data) as StreamEvent;
          if (!data || data.type === "pong") return;
          if (typeof data.event_id === "number") {
            lastEventIdRef.current = data.event_id;
          }

          if (data.type === "log") {
            const p = data.payload;
            const entry: RunLogEntry = {
              bot_run_id: (p.bot_run_id as number | null) ?? null,
              timestamp: String(p.timestamp ?? data.timestamp),
              level: String(p.level ?? "INFO"),
              logger_name: String(p.logger_name ?? "app"),
              node_name: (p.node_name as string | null) ?? null,
              message: String(p.message ?? ""),
            };
            setLiveLogs((prev) => [...prev.slice(-999), entry]);
          } else if (data.type === "node_changed") {
            setCurrentNode((data.payload.node_name as string | null) ?? null);
            queryClient.invalidateQueries({ queryKey: ["runs", "active"] });
          } else if (
            data.type === "application_updated" ||
            data.type === "kpi_tick"
          ) {
            queryClient.invalidateQueries({ queryKey: ["dashboard"] });
            queryClient.invalidateQueries({ queryKey: ["applications"] });
            queryClient.invalidateQueries({ queryKey: ["runs"] });
          } else if (
            data.type === "run_status" ||
            data.type === "checkpoint_created" ||
            data.type === "checkpoint_resolved"
          ) {
            queryClient.invalidateQueries({ queryKey: ["runs"] });
            queryClient.invalidateQueries({ queryKey: ["health"] });
            if (
              data.type === "run_status" &&
              ["completed", "failed", "stopped"].includes(String(data.payload.status))
            ) {
              setCurrentNode(null);
            }
          }
        } catch {
          // ignore malformed event
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (pingTimer) window.clearInterval(pingTimer);
        if (!disposed) {
          reconnectTimer = window.setTimeout(connect, 2500);
        }
      };
    };

    connect();
    return () => {
      disposed = true;
      if (pingTimer) window.clearInterval(pingTimer);
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [queryClient]);

  const clearLiveLogs = () => setLiveLogs([]);

  return { connected, currentNode, liveLogs, clearLiveLogs };
}
