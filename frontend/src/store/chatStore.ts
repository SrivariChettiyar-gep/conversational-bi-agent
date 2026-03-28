import { create } from 'zustand';
import type { ChatStore } from '../types';

export const useChatStore = create<ChatStore>()((set) => ({
  messages: [],
  isStreaming: false,
  currentStage: 'idle',
  sessionId: '',
  addMessage: (msg) => set((state) => ({ messages: [...state.messages, msg] })),
  updateLastMessage: (update) =>
    set((state) => ({
      messages: state.messages.map((msg, i) =>
        i === state.messages.length - 1 ? { ...msg, ...update } : msg
      ),
    })),
  setStreaming: (streaming) => set({ isStreaming: streaming }),
  setStage: (stage) => set({ currentStage: stage as ChatStore['currentStage'] }),
  setSessionId: (id) => set({ sessionId: id }),
  clearMessages: () => set({ messages: [], sessionId: '', currentStage: 'idle' }),
}));
