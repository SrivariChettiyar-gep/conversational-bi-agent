import { useState } from 'react';
import { Light as SyntaxHighlighter } from 'react-syntax-highlighter';
import sql from 'react-syntax-highlighter/dist/esm/languages/hljs/sql';
import { vs, darcula } from 'react-syntax-highlighter/dist/esm/styles/hljs';

SyntaxHighlighter.registerLanguage('sql', sql);

interface SqlDisplayProps {
  sql: string;
  cached?: boolean;
}

export default function SqlDisplay({ sql: sqlCode, cached }: SqlDisplayProps) {
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState(false);
  const isDark = document.documentElement.classList.contains('dark');

  const handleCopy = async (e: React.MouseEvent) => {
    e.stopPropagation();
    await navigator.clipboard.writeText(sqlCode);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="mt-2 rounded-md border border-gray-200 dark:border-gray-700 overflow-hidden">
      <div
        className="flex w-full items-center justify-between px-3 py-1.5 text-xs font-medium
                   text-gray-500 dark:text-gray-400 bg-gray-50 dark:bg-gray-800
                   hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors cursor-pointer"
        onClick={() => setExpanded(!expanded)}
      >
        <span className="flex items-center gap-1">
          <span className={`transition-transform ${expanded ? 'rotate-90' : ''}`}>&#9654;</span>
          SQL
          {cached && (
            <span className="text-xs text-gray-400 dark:text-gray-500 ml-1">cached</span>
          )}
        </span>
        <button
          onClick={handleCopy}
          className="text-xs text-gray-400 dark:text-gray-500 hover:text-gray-600 dark:hover:text-gray-300 px-2 py-0.5 rounded hover:bg-gray-200 dark:hover:bg-gray-600"
        >
          {copied ? 'Copied!' : 'Copy'}
        </button>
      </div>
      {expanded && (
        <SyntaxHighlighter
          language="sql"
          style={isDark ? darcula : vs}
          customStyle={{
            margin: 0,
            padding: '12px',
            fontSize: '13px',
            background: isDark ? '#1f2937' : '#fafafa',
          }}
        >
          {sqlCode}
        </SyntaxHighlighter>
      )}
    </div>
  );
}
