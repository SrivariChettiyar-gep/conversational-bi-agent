interface LoadingIndicatorProps {
  stage: string;
}

export default function LoadingIndicator({ stage }: LoadingIndicatorProps) {
  if (stage === 'idle' || stage === 'complete') return null;

  const text =
    stage === 'generating_sql'
      ? 'Generating SQL query'
      : stage === 'executing'
        ? 'Running query on 33M+ rows'
        : stage === 'generating_insight'
          ? 'Generating insight'
          : 'Processing';

  return (
    <div className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400 py-2">
      <div className="flex gap-1">
        <span className="h-1.5 w-1.5 rounded-full bg-indigo-500 animate-bounce [animation-delay:0ms]" />
        <span className="h-1.5 w-1.5 rounded-full bg-indigo-500 animate-bounce [animation-delay:150ms]" />
        <span className="h-1.5 w-1.5 rounded-full bg-indigo-500 animate-bounce [animation-delay:300ms]" />
      </div>
      <span>{text}...</span>
    </div>
  );
}
