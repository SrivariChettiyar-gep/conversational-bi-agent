import { useRef, useCallback } from 'react';
import { useChatStore } from '../store/chatStore';
import type { Message } from '../types';

export function useChat() {
  const {
    isStreaming,
    currentStage,
    sessionId,
    addMessage,
    updateLastMessage,
    setStreaming,
    setStage,
    setSessionId,
  } = useChatStore();

  const abortRef = useRef<AbortController | null>(null);

  const sendMessage = useCallback(async (question: string) => {
    if (!question.trim()) return;

    // Abort any in-flight request
    if (abortRef.current) {
      abortRef.current.abort();
    }
    const controller = new AbortController();
    abortRef.current = controller;

    // Add user message
    const userMsg: Message = {
      id: crypto.randomUUID(),
      role: 'user',
      content: question,
      timestamp: Date.now(),
    };
    addMessage(userMsg);

    // Add placeholder assistant message
    const assistantMsg: Message = {
      id: crypto.randomUUID(),
      role: 'assistant',
      content: '',
      timestamp: Date.now(),
    };
    addMessage(assistantMsg);

    setStreaming(true);
    setStage('generating_sql');

    try {
      const response = await fetch('/api/v1/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question,
          session_id: sessionId || undefined,
        }),
        signal: controller.signal,
      });

      if (!response.ok) {
        updateLastMessage({
          content: 'Failed to connect to the backend.',
          error: `HTTP ${response.status}: ${response.statusText}`,
          errorType: 'network_error',
        });
        setStreaming(false);
        setStage('error');
        return;
      }

      const reader = response.body?.getReader();
      if (!reader) {
        updateLastMessage({
          content: 'No response stream available.',
          error: 'Stream unavailable',
          errorType: 'network_error',
        });
        setStreaming(false);
        setStage('error');
        return;
      }

      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });

        // Parse SSE events (split by double newline)
        const parts = buffer.split('\n\n');
        buffer = parts.pop() || '';

        for (const part of parts) {
          if (!part.trim()) continue;

          const lines = part.split('\n');
          let eventType = '';
          let eventData = '';

          for (const line of lines) {
            if (line.startsWith('event: ')) {
              eventType = line.slice(7).trim();
            } else if (line.startsWith('data: ')) {
              eventData = line.slice(6);
            }
          }

          if (!eventType || !eventData) continue;

          try {
            const data = JSON.parse(eventData);
            handleSSEEvent(eventType, data);
          } catch {
            // Skip malformed JSON
          }
        }
      }
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        return; // Cancelled by user, ignore
      }
      updateLastMessage({
        content: 'Connection failed. Is the backend running on port 8000?',
        error: String(err),
        errorType: 'network_error',
      });
      setStage('error');
    } finally {
      setStreaming(false);
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
    }
  }, [sessionId, addMessage, updateLastMessage, setStreaming, setStage, setSessionId]);

  function handleSSEEvent(eventType: string, data: Record<string, unknown>) {
    switch (eventType) {
      case 'status':
        setStage(data.stage as string);
        if (data.session_id && !sessionId) {
          setSessionId(data.session_id as string);
        }
        break;

      case 'sql':
        updateLastMessage({
          content: (data.explanation as string) || '',
          sql: (data.sql as string) || undefined,
          isCached: (data.cached as boolean) || false,
        });
        break;

      case 'result':
        updateLastMessage({
          data: {
            columns: data.columns as string[],
            rows: data.rows as unknown[][],
            row_count: data.row_count as number,
            truncated: data.truncated as boolean,
            execution_time_ms: data.execution_time_ms as number | undefined,
          },
        });
        break;

      case 'chart':
        updateLastMessage({
          chartType: (data.chart_type as string) as Message['chartType'],
          chartConfig: data.chart_config as Message['chartConfig'],
        });
        break;

      case 'insight':
        updateLastMessage({ insight: data.text as string });
        break;

      case 'error':
        updateLastMessage({
          error: data.message as string,
          errorType: (data.type as string) as Message['errorType'],
        });
        setStage('error');
        break;

      case 'done':
        setStage(data.status === 'complete' ? 'complete' : 'idle');
        break;
    }
  }

  const cancelRequest = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
      setStreaming(false);
      setStage('idle');
    }
  }, [setStreaming, setStage]);

  return { sendMessage, cancelRequest, isStreaming, currentStage };
}
