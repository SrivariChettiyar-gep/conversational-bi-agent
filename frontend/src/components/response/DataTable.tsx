import { useState } from 'react';

interface DataTableProps {
  columns: string[];
  rows: unknown[][];
  rowCount: number;
}

const PAGE_SIZE = 25;

function formatCell(value: unknown): string {
  if (value === null || value === undefined) return '-';
  if (typeof value === 'number') return value.toLocaleString();
  if (typeof value === 'boolean') return value ? 'true' : 'false';
  return String(value);
}

function isNumeric(value: unknown): boolean {
  return typeof value === 'number';
}

function downloadCSV(columns: string[], rows: unknown[][]): void {
  const header = columns.join(',');
  const csvRows = rows.map((row) =>
    row.map((cell) => {
      const str = String(cell ?? '');
      return str.includes(',') || str.includes('"') || str.includes('\n')
        ? `"${str.replace(/"/g, '""')}"`
        : str;
    }).join(',')
  );
  const csv = [header, ...csvRows].join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `query_result_${Date.now()}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export default function DataTable({ columns, rows, rowCount }: DataTableProps) {
  const [page, setPage] = useState(0);

  const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const start = page * PAGE_SIZE;
  const pageRows = rows.slice(start, start + PAGE_SIZE);

  return (
    <div>
      <div className="overflow-x-auto rounded-lg border border-gray-200 dark:border-gray-700">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-gray-50 dark:bg-gray-800">
              {columns.map((col) => (
                <th
                  key={col}
                  className="sticky top-0 bg-gray-50 dark:bg-gray-800 px-3 py-2 text-left text-xs font-medium
                             text-gray-600 dark:text-gray-400 border-b border-gray-200 dark:border-gray-700 whitespace-nowrap"
                >
                  {col.replace(/_/g, ' ')}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {pageRows.map((row, ri) => (
              <tr key={ri} className={ri % 2 === 0
                ? 'bg-white dark:bg-gray-900'
                : 'bg-gray-50/50 dark:bg-gray-800/50'
              }>
                {row.map((cell, ci) => (
                  <td
                    key={ci}
                    className={`px-3 py-1.5 border-b border-gray-100 dark:border-gray-800 whitespace-nowrap max-w-[200px]
                               truncate text-gray-700 dark:text-gray-300 ${isNumeric(cell) ? 'text-right font-mono' : ''}`}
                    title={String(cell ?? '')}
                  >
                    {formatCell(cell)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination + download */}
      <div className="flex items-center justify-between mt-2 text-xs text-gray-500 dark:text-gray-400">
        <span>
          Showing {start + 1}-{Math.min(start + PAGE_SIZE, rows.length)} of {rowCount.toLocaleString()} rows
        </span>
        <div className="flex items-center gap-3">
          <button
            onClick={() => downloadCSV(columns, rows)}
            className="flex items-center gap-1 text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300"
          >
            <svg width="12" height="12" viewBox="0 0 16 16" fill="currentColor">
              <path d="M8 12l-4-4h2.5V4h3v4H12L8 12z"/>
              <path d="M2 13h12v1.5H2z"/>
            </svg>
            Download CSV
          </button>
          {totalPages > 1 && (
            <div className="flex items-center gap-2">
              <button
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                disabled={page === 0}
                className="px-2 py-1 rounded border border-gray-200 dark:border-gray-700
                           hover:bg-gray-50 dark:hover:bg-gray-800
                           disabled:opacity-40 disabled:cursor-not-allowed"
              >
                Prev
              </button>
              <span>Page {page + 1} of {totalPages}</span>
              <button
                onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                disabled={page >= totalPages - 1}
                className="px-2 py-1 rounded border border-gray-200 dark:border-gray-700
                           hover:bg-gray-50 dark:hover:bg-gray-800
                           disabled:opacity-40 disabled:cursor-not-allowed"
              >
                Next
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
