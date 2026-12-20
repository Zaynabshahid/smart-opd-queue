import { useCallback, useEffect, useRef, useState } from "react";

import { api, WS_URL } from "./api.js";

// Listen to the hall screen feed (/ws/display). Reconnects with a growing
// delay if the link drops. onMessage gets every parsed message.
export function useDisplayFeed(onMessage) {
  const [connected, setConnected] = useState(false);
  const handler = useRef(onMessage);
  handler.current = onMessage;

  useEffect(() => {
    let socket;
    let retry;
    let delay = 500;
    let stopped = false;

    function open() {
      socket = new WebSocket(WS_URL + "/ws/display");
      socket.onopen = () => {
        delay = 500;
        setConnected(true);
      };
      socket.onmessage = (e) => {
        try {
          handler.current(JSON.parse(e.data));
        } catch {
          /* ignore anything that is not JSON */
        }
      };
      socket.onclose = () => {
        setConnected(false);
        if (!stopped) {
          retry = setTimeout(open, delay);
          delay = Math.min(delay * 2, 8000);
        }
      };
    }
    open();
    const ping = setInterval(() => socket && socket.readyState === 1 && socket.send("ping"), 20000);
    return () => {
      stopped = true;
      clearTimeout(retry);
      clearInterval(ping);
      socket && socket.close();
    };
  }, []);

  return connected;
}

// Fetch a GET endpoint and fetch it again whenever anything happens in the
// OPD (token issued, triage, call). Staff screens stay in step this way.
export function useLiveResource(path) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const reload = useCallback(async () => {
    try {
      setData(await api.get(path));
      setError(null);
    } catch (err) {
      setError(err.message);
    }
  }, [path]);

  useEffect(() => {
    reload();
  }, [reload]);

  const connected = useDisplayFeed((msg) => {
    if (msg.type !== "pong") reload();
  });

  return { data, error, reload, connected };
}
