import { useState } from 'react';
import type { Message } from '../../types';
import SqlDisplay from './SqlDisplay';
import DynamicChart from './DynamicChart';
import DataTable from './DataTable';

interface ResponseCardProps {
  message: Message;
}

function formatExecTime(ms: number): string {
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`;
}

export default function ResponseCard({ message }: ResponseCardProps) {
  const { content, sql, isCached, data, chartType, chartConfig, insight, error, errorType } = message;
  const [viewMode, setViewMode] = useState<'chart' | 'table'>('chart');

  const hasChart = chartType && chartType !== 'table' && chartType !== 'number';
  const showToggle = hasChart && data;

  return (
    <div className="space-y-2">
      {/* Explanation */}
      {content && <p className="text-sm text-gray-800 dark:text-gray-200">{content}</p>}

      {/* Error */}
      {error && (
        <div className="flex items-start gap-2 text-sm bg-red-50 dark:bg-red-950 border border-red-200 dark:border-red-800 rounded-lg px-3 py-2.5">
          <span className="text-red-500 mt-0.5">
            {errorType === 'input_blocked' ? '\u{1F6E1}' :
             errorType === 'timeout' ? '\u{23F1}' :
             errorType === 'permission_denied' ? '\u{1F512}' :
             errorType === 'unanswerable' ? '\u{2139}' :
             '\u26A0'}
          </span>
          <div>
            <p className="text-red-700 dark:text-red-400">{error}</p>
            {errorType && (
              <p className="text-xs text-red-400 dark:text-red-500 mt-0.5">{errorType.replace(/_/g, ' ')}</p>
            )}
          </div>
        </div>
      )}

      {/* SQL */}
      {sql && <SqlDisplay sql={sql} cached={isCached} />}

      {/* Visualization */}
      {data && !error && (
        <div className="mt-3">
          {/* Toggle */}
          {showToggle && (
            <div className="flex gap-1 mb-3">
              <button
                onClick={() => setViewMode('chart')}
                className={`px-3 py-1 rounded text-xs font-medium transition-colors
                  ${viewMode === 'chart'
                    ? 'bg-indigo-100 dark:bg-indigo-900 text-indigo-700 dark:text-indigo-300'
                    : 'bg-gray-100 dark:bg-gray-700 text-gray-500 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-600'
                  }`}
              >
                Chart
              </button>
              <button
                onClick={() => setViewMode('table')}
                className={`px-3 py-1 rounded text-xs font-medium transition-colors
                  ${viewMode === 'table'
                    ? 'bg-indigo-100 dark:bg-indigo-900 text-indigo-700 dark:text-indigo-300'
                    : 'bg-gray-100 dark:bg-gray-700 text-gray-500 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-600'
                  }`}
              >
                Table
              </button>
            </div>
          )}

          {/* Chart or table */}
          {viewMode === 'chart' && chartType && chartType !== 'table' && chartConfig ? (
            <DynamicChart chartType={chartType} chartConfig={chartConfig as DynamicChartConfig} data={data} />
          ) : (
            <DataTable columns={data.columns} rows={data.rows} rowCount={data.row_count} />
          )}

          {/* Execution time + truncation notice */}
          <div className="flex items-center justify-between mt-2">
            {data.truncated && (
              <p className="text-xs text-gray-400 dark:text-gray-500">
                Showing {data.rows.length.toLocaleString()} of {data.row_count.toLocaleString()} total rows
              </p>
            )}
            {data.execution_time_ms !== undefined && (
              <p className="text-xs text-gray-400 dark:text-gray-500 ml-auto">
                Completed in {formatExecTime(data.execution_time_ms)}
                {' · '}
                {data.row_count.toLocaleString()} rows
              </p>
            )}
          </div>
        </div>
      )}

      {/* Insight callout */}
      {insight && (
        <div className="mt-3 px-4 py-3 bg-amber-50 dark:bg-amber-950 border border-amber-200 dark:border-amber-800 rounded-lg text-sm text-amber-900 dark:text-amber-200">
          <span className="font-medium">&#128161; Insight: </span>{insight}
        </div>
      )}
    </div>
  );
}

type DynamicChartConfig = {
  x_column: string;
  y_column: string;
  title: string;
  value?: number;
  label?: string;
  chart_type?: string;
};
