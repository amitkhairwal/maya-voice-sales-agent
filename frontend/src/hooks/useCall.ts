import { useCallback, useEffect, useRef, useState } from "react";
import type { SearchEvent, Turn } from "../lib/api";

export type CallStatus = "idle" | "connecting" | "live" | "ended" | "error";
export type CallNotice = { kind: "lead" | "handoff" | "gap"; text: string };

/**
 * One voice call with Maya over a WebSocket.
 * Sends mic audio (webm/opus chunks every 250 ms); receives JSON events + mp3 audio.
 */
export function useCall(channel: "browser" | "customer" = "browser") {
  const [status, setStatus] = useState<CallStatus>("idle");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [interim, setInterim] = useState("");
  const [search, setSearch] = useState<SearchEvent | null>(null);
  const [notices, setNotices] = useState<CallNotice[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const [latency, setLatency] = useState<number | null>(null);
  const [callId, setCallId] = useState<number | null>(null);
  const [startedAt, setStartedAt] = useState<number | null>(null);

  const ws = useRef<WebSocket | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const queue = useRef<ArrayBuffer[]>([]);
  const current = useRef<HTMLAudioElement | null>(null);

  const playNext = useCallback(() => {
    const next = queue.current.shift();
    if (!next) {
      current.current = null;
      setSpeaking(false);
      return;
    }
    const url = URL.createObjectURL(new Blob([next], { type: "audio/mpeg" }));
    const audio = new Audio(url);
    current.current = audio;
    setSpeaking(true);
    audio.onended = audio.onerror = () => {
      URL.revokeObjectURL(url);
      playNext();
    };
    audio.play().catch(() => playNext());
  }, []);

  const stopAudio = useCallback(() => {
    queue.current = [];
    current.current?.pause();
    current.current = null;
    setSpeaking(false);
  }, []);

  const cleanup = useCallback(() => {
    recorder.current?.state === "recording" && recorder.current.stop();
    stream.current?.getTracks().forEach((t) => t.stop());
    recorder.current = null;
    stream.current = null;
  }, []);

  const handleEvent = useCallback(
    (msg: any) => {
      switch (msg.type) {
        case "call_started":
          setCallId(msg.call_id);
          setStatus("live");
          setStartedAt(Date.now());
          break;
        case "transcript":
          if (msg.final) {
            setInterim("");
            setTurns((t) => [...t, { role: "caller", text: msg.text }]);
          } else {
            setInterim(msg.text);
            if (current.current) stopAudio(); // caller is talking over Maya
          }
          break;
        case "agent_text":
          setTurns((t) => {
            const last = t[t.length - 1];
            if (last && last.role === "maya" && !last.done) {
              return [...t.slice(0, -1), { ...last, text: `${last.text} ${msg.text}` }];
            }
            return [...t, { role: "maya", text: msg.text }];
          });
          break;
        case "agent_done":
          setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, done: true } : x)));
          break;
        case "interrupt":
          stopAudio();
          setTurns((t) => t.map((x, i) => (i === t.length - 1 && x.role === "maya" ? { ...x, done: true } : x)));
          break;
        case "search":
          setSearch(msg as SearchEvent);
          break;
        case "lead":
          setNotices((n) => [...n, { kind: "lead", text: `Lead saved: ${msg.name}${msg.phone ? ` · ${msg.phone}` : ""}` }]);
          break;
        case "handoff":
          setNotices((n) => [...n, { kind: "handoff", text: `Sent to human queue: ${msg.reason}` }]);
          break;
        case "gap":
          setNotices((n) => [...n, { kind: "gap", text: `Knowledge gap logged: ${msg.question}` }]);
          break;
        case "latency":
          setLatency(msg.ms);
          break;
        case "error":
          setError(msg.message);
          break;
        case "call_ended":
          setStatus((s) => (s === "error" ? s : "ended"));
          break;
      }
    },
    [stopAudio],
  );

  const start = useCallback(async () => {
    setError(null);
    setTurns([]);
    setInterim("");
    setSearch(null);
    setNotices([]);
    setLatency(null);
    setStatus("connecting");

    if (!navigator.mediaDevices?.getUserMedia) {
      setError("This browser cannot use the microphone here. Open the page on localhost or an https:// link.");
      setStatus("error");
      return;
    }
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({
        // Echo cancellation stops Maya hearing her own voice from the speakers.
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
    } catch {
      setError("Microphone permission was denied.");
      setStatus("error");
      return;
    }

    const proto = location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(`${proto}://${location.host}/ws/call?channel=${channel}`);
    socket.binaryType = "arraybuffer";
    ws.current = socket;

    socket.onopen = () => {
      const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "";
      const rec = new MediaRecorder(stream.current!, mime ? { mimeType: mime } : undefined);
      rec.ondataavailable = (e) => {
        if (e.data.size > 0 && socket.readyState === WebSocket.OPEN) socket.send(e.data);
      };
      rec.start(250);
      recorder.current = rec;
    };
    socket.onmessage = (e) => {
      if (e.data instanceof ArrayBuffer) {
        queue.current.push(e.data);
        if (!current.current) playNext();
      } else {
        handleEvent(JSON.parse(e.data));
      }
    };
    socket.onerror = () => setError("Connection to the server failed. Is the backend running?");
    socket.onclose = () => {
      cleanup();
      setStatus((s) => (s === "connecting" || s === "error" ? "error" : "ended"));
    };
  }, [channel, cleanup, handleEvent, playNext]);

  const stop = useCallback(() => {
    cleanup();
    stopAudio();
    const socket = ws.current;
    if (socket && socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: "stop" }));
  }, [cleanup, stopAudio]);

  useEffect(
    () => () => {
      cleanup();
      ws.current?.close();
    },
    [cleanup],
  );

  return { status, turns, interim, search, notices, error, speaking, latency, callId, startedAt, start, stop };
}
