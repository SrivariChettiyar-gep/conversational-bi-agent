import { useEffect, useRef } from 'react';
import type { Message } from '../../types';
import LoadingIndicator from './LoadingIndicator';
import ResponseCard from '../response/ResponseCard';

interface MessageListProps {
  messages: Message[];
  currentStage: string;
  isStreaming: boolean;
}

export default function MessageList({ messages, currentStage, isStreaming }: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, currentStage]);

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6 scrollbar-hide">
      <div className="mx-auto max-w-3xl space-y-4">
        {messages.map((msg) => (
          <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div
              className={`max-w-[85%] rounded-lg px-4 py-3 ${
                msg.role === 'user'
                  ? 'bg-indigo-600 text-white'
                  : 'bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 shadow-sm'
              }`}
            >
              {msg.role === 'user' ? (
                <p className="text-sm">{msg.content}</p>
              ) : (
                <ResponseCard message={msg} />
              )}
            </div>
          </div>
        ))}

        {isStreaming && (
          <div className="flex justify-start">
            <div className="max-w-[85%] px-4">
              <LoadingIndicator stage={currentStage} />
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>
    </div>
  );
}
