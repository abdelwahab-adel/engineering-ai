/**
 * useEngineeringChat — React hook to talk to the backend.
 * Supports streaming SSE responses.
 */
import { useState, useCallback, useRef } from "react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function useEngineeringChat({ module = "civil", projectId = null } = {}) {
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const abortRef = useRef(null);

  const getToken = () => localStorage.getItem("access_token");

  const sendMessage = useCallback(async (userText) => {
    if (!userText.trim() || isLoading) return;

    const userMsg = { role: "user", content: userText };
    const updatedHistory = [...messages, userMsg];
    setMessages(updatedHistory);
    setIsLoading(true);
    setError(null);

    // Placeholder for the streaming assistant reply
    const assistantPlaceholder = { role: "assistant", content: "" };
    setMessages([...updatedHistory, assistantPlaceholder]);

    try {
      abortRef.current = new AbortController();

      const res = await fetch(`${API}/api/chat/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify({
          messages: updatedHistory,
          module,
          project_id: projectId,
          stream: true,
        }),
        signal: abortRef.current.signal,
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let accumulated = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split("\n").filter((l) => l.startsWith("data: "));

        for (const line of lines) {
          const data = line.slice(6);
          if (data === "[DONE]") break;

          try {
            const parsed = JSON.parse(data);
            if (parsed.text) {
              accumulated += parsed.text;
              setMessages((prev) => {
                const next = [...prev];
                next[next.length - 1] = { role: "assistant", content: accumulated };
                return next;
              });
            }
          } catch {
            // partial JSON chunk — ignore
          }
        }
      }
    } catch (err) {
      if (err.name !== "AbortError") {
        setError(err.message);
        setMessages((prev) => prev.slice(0, -1)); // remove empty assistant bubble
      }
    } finally {
      setIsLoading(false);
    }
  }, [messages, module, projectId, isLoading]);

  const stop = useCallback(() => {
    abortRef.current?.abort();
    setIsLoading(false);
  }, []);

  const reset = useCallback(() => {
    setMessages([]);
    setError(null);
  }, []);

  return { messages, isLoading, error, sendMessage, stop, reset };
}


/**
 * Upload a file and index it into the project's knowledge base.
 */
export async function uploadDocument(file, projectId) {
  const token = localStorage.getItem("access_token");
  const form = new FormData();
  form.append("file", file);
  form.append("project_id", projectId);

  const res = await fetch(`${API}/api/upload/`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });

  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "فشل رفع الملف");
  }
  return res.json();
}


/**
 * Auth helpers
 */
export async function login(email, password) {
  const res = await fetch(`${API}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new Error("بيانات الدخول غير صحيحة");
  const data = await res.json();
  localStorage.setItem("access_token", data.access_token);
  return data.user;
}

export async function register(name, email, password) {
  const res = await fetch(`${API}/api/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, email, password }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "فشل إنشاء الحساب");
  }
  const data = await res.json();
  localStorage.setItem("access_token", data.access_token);
  return data.user;
}
