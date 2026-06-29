'use client';

import { useEffect, useRef } from 'react';

interface PlotlyChartProps {
  specString: string;
}

export default function PlotlyChart({ specString }: PlotlyChartProps) {
  const chartRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!chartRef.current || !specString) return;

    type PlotlyType = { newPlot: (...args: unknown[]) => void; purge: (container: HTMLElement) => void };
    let PlotlyInstance: PlotlyType | null = null;
    const container = chartRef.current;

    const renderChart = async () => {
      try {
        const PlotlyModule = await import('plotly.js-dist-min');
        PlotlyInstance = PlotlyModule.default || PlotlyModule;
        
        const spec = JSON.parse(specString);
        
        // Ensure default styling compatible with dark theme dashboards
        if (spec.layout) {
          spec.layout.paper_bgcolor = spec.layout.paper_bgcolor || 'rgba(0,0,0,0)';
          spec.layout.plot_bgcolor = spec.layout.plot_bgcolor || 'rgba(0,0,0,0)';
          spec.layout.font = spec.layout.font || { color: '#f8fafc' };
          // Responsive layout margins
          spec.layout.margin = spec.layout.margin || { t: 50, r: 30, b: 50, l: 50 };
        }

        PlotlyInstance?.newPlot(container, spec.data, spec.layout, {
          responsive: true,
          displayModeBar: 'hover',
        });
      } catch (e) {
        console.error('Failed to render Plotly chart:', e);
      }
    };

    renderChart();

    return () => {
      if (PlotlyInstance && container) {
        try {
          PlotlyInstance.purge(container);
        } catch (err) {
          console.warn('Plotly purge error during unmount:', err);
        }
      }
    };
  }, [specString]);

  return (
    <div className="w-full rounded-2xl bg-slate-900/30 backdrop-blur-md p-4 border border-slate-800/60 shadow-xl">
      <div ref={chartRef} className="w-full min-h-[380px]" />
    </div>
  );
}
