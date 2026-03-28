export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sql?: string;
  isCached?: boolean;
  data?: QueryResult;
  chartType?: ChartType;
  chartConfig?: ChartConfig;
  insight?: string;
  error?: string;
  errorType?: 'input_blocked' | 'sql_blocked' | 'execution_error' | 'network_error' | 'unanswerable' | 'timeout' | 'permission_denied';
  timestamp: number;
}

export type ChartType = 'bar' | 'line' | 'pie' | 'table' | 'number';

export interface ChartConfig {
  x_column: string;
  y_column: string;
  title: string;
}

export interface QueryResult {
  columns: string[];
  rows: any[][];
  row_count: number;
  truncated?: boolean;
  execution_time_ms?: number;
}

export interface ChatStore {
  messages: Message[];
  isStreaming: boolean;
  currentStage: 'idle' | 'generating_sql' | 'executing' | 'complete' | 'error';
  sessionId: string;
  addMessage: (msg: Message) => void;
  updateLastMessage: (update: Partial<Message>) => void;
  setStreaming: (streaming: boolean) => void;
  setStage: (stage: string) => void;
  setSessionId: (id: string) => void;
  clearMessages: () => void;
}

export interface SSEEvent {
  event: 'status' | 'sql' | 'result' | 'chart' | 'insight' | 'error' | 'done';
  data: Record<string, any>;
}
