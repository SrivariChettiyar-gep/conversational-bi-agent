import { useRef, useCallback } from 'react';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  LineChart, Line,
  PieChart, Pie, Cell, Legend,
} from 'recharts';
import type { ChartType, QueryResult } from '../../types';

const COLORS = ['#6366f1', '#f59e0b', '#10b981', '#ef4444', '#8b5cf6', '#ec4899', '#06b6d4', '#84cc16'];

interface DynamicChartProps {
  chartType: ChartType;
  chartConfig: { x_column: string; y_column: string; title: string; value?: number; label?: string; chart_type?: string };
  data: QueryResult;
}

function transformData(data: QueryResult): Record<string, unknown>[] {
  return data.rows.map((row) =>
    Object.fromEntries(data.columns.map((col, i) => [col, row[i]]))
  );
}

function downloadChartPNG(containerEl: HTMLDivElement): void {
  const svg = containerEl.querySelector('svg');
  if (!svg) return;

  const svgData = new XMLSerializer().serializeToString(svg);
  const svgRect = svg.getBoundingClientRect();
  const canvas = document.createElement('canvas');
  const scale = 2;
  canvas.width = svgRect.width * scale;
  canvas.height = svgRect.height * scale;

  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const img = new Image();
  img.onload = () => {
    ctx.fillStyle = 'white';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.scale(scale, scale);
    ctx.drawImage(img, 0, 0);
    const url = canvas.toDataURL('image/png');
    const a = document.createElement('a');
    a.href = url;
    a.download = `chart_${Date.now()}.png`;
    a.click();
  };
  img.src = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(svgData)));
}

export default function DynamicChart({ chartType, chartConfig, data }: DynamicChartProps) {
  const chartRef = useRef<HTMLDivElement>(null);
  const isDark = document.documentElement.classList.contains('dark');

  const handleDownloadPNG = useCallback(() => {
    if (chartRef.current) downloadChartPNG(chartRef.current);
  }, []);

  if (!data || !data.rows.length) {
    return <div className="py-4 text-center text-sm text-gray-400 dark:text-gray-500">No data to display</div>;
  }

  const title = chartConfig?.title || 'Query Results';
  const axisColor = isDark ? '#9ca3af' : '#6b7280';
  const gridColor = isDark ? '#374151' : '#e5e7eb';
  const tooltipStyle = isDark
    ? { backgroundColor: '#1f2937', border: '1px solid #374151', color: '#f3f4f6' }
    : {};

  if (chartType === 'number') {
    const value = chartConfig?.value ?? data.rows[0]?.[0] ?? 0;
    const label = chartConfig?.label || data.columns[0] || 'Value';
    return (
      <div className="flex flex-col items-center justify-center py-8">
        <p className="text-sm text-gray-500 dark:text-gray-400 mb-1">{title}</p>
        <p className="text-4xl font-bold text-indigo-600 dark:text-indigo-400">
          {typeof value === 'number' ? value.toLocaleString() : String(value)}
        </p>
        <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">{label.replace(/_/g, ' ')}</p>
      </div>
    );
  }

  const chartData = transformData(data);
  const xCol = chartConfig?.x_column || data.columns[0];
  const yCol = chartConfig?.y_column || (data.columns[1] ?? data.columns[0]);

  return (
    <div>
      <p className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">{title}</p>

      <div ref={chartRef}>
        {chartType === 'bar' && (
          <ResponsiveContainer width="100%" height={400}>
            <BarChart data={chartData} margin={{ top: 5, right: 20, bottom: 80, left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={gridColor} opacity={0.5} />
              <XAxis
                dataKey={xCol}
                angle={-45}
                textAnchor="end"
                height={100}
                tick={{ fontSize: 12, fill: axisColor }}
                interval={0}
              />
              <YAxis tick={{ fontSize: 12, fill: axisColor }} />
              <Tooltip contentStyle={tooltipStyle} />
              <Bar dataKey={yCol} fill="#6366f1" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        )}

        {chartType === 'line' && (
          <ResponsiveContainer width="100%" height={400}>
            <LineChart data={chartData} margin={{ top: 5, right: 20, bottom: 20, left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={gridColor} opacity={0.5} />
              <XAxis dataKey={xCol} tick={{ fontSize: 12, fill: axisColor }} />
              <YAxis tick={{ fontSize: 12, fill: axisColor }} />
              <Tooltip contentStyle={tooltipStyle} />
              <Line type="monotone" dataKey={yCol} stroke="#6366f1" strokeWidth={2} dot={{ r: 3 }} />
            </LineChart>
          </ResponsiveContainer>
        )}

        {chartType === 'pie' && (
          <ResponsiveContainer width="100%" height={400}>
            <PieChart>
              <Pie
                data={chartData}
                nameKey={xCol}
                dataKey={yCol}
                cx="50%"
                cy="50%"
                outerRadius={150}
                label={(entry) => (entry as unknown as Record<string, unknown>)[xCol] as string}
              >
                {chartData.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Pie>
              <Legend wrapperStyle={{ color: axisColor }} />
              <Tooltip contentStyle={tooltipStyle} />
            </PieChart>
          </ResponsiveContainer>
        )}
      </div>

      <button
        onClick={handleDownloadPNG}
        className="mt-2 flex items-center gap-1 text-xs text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300"
      >
        <svg width="12" height="12" viewBox="0 0 16 16" fill="currentColor">
          <path d="M8 12l-4-4h2.5V4h3v4H12L8 12z"/>
          <path d="M2 13h12v1.5H2z"/>
        </svg>
        Download PNG
      </button>
    </div>
  );
}
