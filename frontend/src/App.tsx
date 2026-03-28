import { useEffect, useState } from 'react';
import { useChatStore } from './store/chatStore';
import { useChat } from './hooks/useChat';
import MessageList from './components/chat/MessageList';
import ChatInput from './components/chat/ChatInput';

const SUGGESTIONS = [
  'Top 10 most ordered products',
  'Orders by hour of day',
  'Reorder rate by department',
  'Average basket size per order',
  'Most popular aisles in produce',
  'Order patterns by day of week',
];

function useDarkMode() {
  const [dark, setDark] = useState<boolean>(() => {
    const stored = localStorage.getItem('theme');
    if (stored) return stored === 'dark';
    return window.matchMedia('(prefers-color-scheme: dark)').matches;
  });

  useEffect(() => {
    if (dark) {
      document.documentElement.classList.add('dark');
      localStorage.setItem('theme', 'dark');
    } else {
      document.documentElement.classList.remove('dark');
      localStorage.setItem('theme', 'light');
    }
  }, [dark]);

  return [dark, () => setDark((d) => !d)] as const;
}

function App() {
  const { messages, isStreaming, currentStage, clearMessages } = useChatStore();
  const { sendMessage, cancelRequest } = useChat();
  const [backendOk, setBackendOk] = useState<boolean | null>(null);
  const [dark, toggleDark] = useDarkMode();

  const isEmpty = messages.length === 0;

  // Health check on mount
  useEffect(() => {
    fetch('/api/v1/health')
      .then((r) => r.ok ? setBackendOk(true) : setBackendOk(false))
      .catch(() => setBackendOk(false));
  }, []);

  // Escape to cancel
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isStreaming) cancelRequest();
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [isStreaming, cancelRequest]);

  return (
    <div className="flex h-full flex-col bg-gray-50 dark:bg-gray-950">
      {/* Header */}
      <header className="flex items-center justify-between border-b border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 px-4 py-3">
        <div className="flex items-center gap-3">
          <div>
            <h1 className="text-lg font-semibold text-gray-900 dark:text-gray-100">Instacart BI Agent</h1>
            <div className="flex items-center gap-1.5">
              <span
                className={`h-2 w-2 rounded-full ${
                  backendOk === true ? 'bg-green-500' : backendOk === false ? 'bg-red-500' : 'bg-gray-300'
                }`}
              />
              <p className="text-xs text-gray-500 dark:text-gray-400">
                {backendOk === true ? 'Connected' : backendOk === false ? 'Backend offline' : 'Checking...'}
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {/* Dark mode toggle */}
          <button
            onClick={toggleDark}
            className="rounded-md p-1.5 text-gray-500 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
            title={dark ? 'Switch to light mode' : 'Switch to dark mode'}
          >
            {dark ? (
              /* Sun icon */
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="12" r="5"/>
                <line x1="12" y1="1" x2="12" y2="3"/>
                <line x1="12" y1="21" x2="12" y2="23"/>
                <line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/>
                <line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/>
                <line x1="1" y1="12" x2="3" y2="12"/>
                <line x1="21" y1="12" x2="23" y2="12"/>
                <line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/>
                <line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>
              </svg>
            ) : (
              /* Moon icon */
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
              </svg>
            )}
          </button>

          {!isEmpty && (
            <button
              onClick={clearMessages}
              className="rounded-md border border-gray-300 dark:border-gray-600 px-3 py-1.5 text-xs font-medium
                         text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
            >
              New Chat
            </button>
          )}
        </div>
      </header>

      {/* Main content */}
      {isEmpty ? (
        <div className="flex flex-1 flex-col items-center justify-center px-4">
          <div className="text-center mb-8">
            <h2 className="text-2xl font-semibold text-gray-800 dark:text-gray-100 mb-2">
              What would you like to know?
            </h2>
            <p className="text-gray-500 dark:text-gray-400">
              Ask questions about 3.4M Instacart orders across 50K products
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-2xl w-full">
            {SUGGESTIONS.map((q) => (
              <button
                key={q}
                onClick={() => sendMessage(q)}
                className="rounded-lg border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800
                           px-4 py-3 text-left text-sm text-gray-700 dark:text-gray-300 shadow-sm
                           hover:border-indigo-300 hover:bg-indigo-50 dark:hover:bg-gray-700
                           transition-colors"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      ) : (
        <MessageList
          messages={messages}
          currentStage={currentStage}
          isStreaming={isStreaming}
        />
      )}

      {/* Input */}
      <ChatInput onSend={sendMessage} disabled={isStreaming} />
    </div>
  );
}

export default App;
