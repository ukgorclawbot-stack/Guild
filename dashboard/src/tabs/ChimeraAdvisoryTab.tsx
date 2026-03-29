/* eslint-disable @typescript-eslint/no-unused-vars */
import React, { useEffect, useState } from 'react';
import { Shield, ShieldAlert, CheckCircle, XCircle, AlertTriangle, RefreshCw, FileText, ChevronDown, ChevronUp, ExternalLink, X, Pin, PinOff } from 'lucide-react';
import { listen } from '@tauri-apps/api/event';

interface ChimeraStep {
  index: number;
  status: 'PASS' | 'FAIL';
  code: string;
  label: string;
}

interface ChimeraStatus {
  success: boolean;
  overall_status: 'PASS' | 'FAIL' | 'UNKNOWN';
  suite_code: string;
  steps: ChimeraStep[];
  warnings: string[];
  timestamp: string;
  summary_md_path: string;
  error?: string;
}

interface ChimeraAdvisoryTabProps {
  onDismiss?: () => void;
  isOverlay?: boolean;
}

const ChimeraAdvisoryTab: React.FC<ChimeraAdvisoryTabProps> = ({ onDismiss, isOverlay }) => {
  const [data, setData] = useState<ChimeraStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedSteps, setExpandedSteps] = useState<Record<number, boolean>>({});
  const [isPinned, setIsPinned] = useState(false);
  const [context, setContext] = useState<{ appId: string; windowTitle: string }>(() => {
    const params = new URLSearchParams(window.location.search);
    return {
      appId: params.get('app_id') || 'Unknown',
      windowTitle: params.get('window_title') || 'Unknown focus'
    };
  });

  const fetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      // In a real scenario, we might pass the appId to get app-specific governance status
      const response = await fetch('/governance/chimera/status');
      const result = await response.json();
      if (result.success) {
        setData(result);
      } else {
        setError(result.error || 'Failed to fetch Chimera status');
      }
    } catch (err) {
      setError('Network error while fetching Chimera status');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();

    // Listen for context updates if in overlay mode
    const unlisten = listen<{ app_id: string; window_title: string }>('aas://window-context-update', (event) => {
      setContext({
        appId: event.payload.app_id,
        windowTitle: event.payload.window_title
      });
      // Optionally re-fetch data for the new context
      // fetchData(); 
    });

    return () => {
      unlisten.then(fn => fn());
    };
  }, []);

  // Notify main window of pin state changes if in overlay mode
  useEffect(() => {
    if (isOverlay) {
      import('@tauri-apps/api/event').then(({ emit }) => {
        emit('aas://window-pin-update', { label: 'chimera-overlay', isPinned });
      });
    }
  }, [isPinned, isOverlay]);

  const toggleStep = (index: number) => {
    setExpandedSteps(prev => ({ ...prev, [index]: !prev[index] }));
  };

  if (loading) {
    return (
      <div className={`flex flex-col items-center justify-center space-y-4 ${isOverlay ? 'h-full bg-slate-950/80 p-8 rounded-2xl border border-indigo-500/50 backdrop-blur-xl' : 'h-64'}`}>
        <RefreshCw className="w-8 h-8 animate-spin text-blue-500" />
        <p className="text-gray-400">Running Chimera V2 Contract Suite...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className={`p-6 bg-red-900/20 border border-red-500/50 rounded-lg ${isOverlay ? 'shadow-2xl backdrop-blur-xl' : ''}`}>
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center space-x-3 text-red-400">
            <AlertTriangle className="w-6 h-6" />
            <h2 className="text-xl font-bold">Error</h2>
          </div>
          {onDismiss && <button onClick={onDismiss}><X className="w-5 h-5 text-red-400 hover:text-white" /></button>}
        </div>
        <p className="text-red-200">{error}</p>
        <button 
          onClick={fetchData}
          className="mt-4 px-4 py-2 bg-red-600 hover:bg-red-500 text-white rounded transition-colors"
        >
          Retry
        </button>
      </div>
    );
  }

  const isPass = data?.overall_status === 'PASS';

  return (
    <div className={`space-y-6 animate-in fade-in duration-500 ${isOverlay ? 'p-6 bg-slate-950/90 rounded-2xl border border-indigo-500/30 backdrop-blur-2xl shadow-2xl h-full overflow-y-auto' : ''}`}>
      {/* Header / Summary Shield */}
      <div className={`p-8 rounded-xl border ${isPass ? 'bg-green-900/10 border-green-500/30' : 'bg-red-900/10 border-red-500/30'} flex items-center justify-between`}>
        <div className="flex items-center space-x-6">
          <div className={`p-4 rounded-full ${isPass ? 'bg-green-500/20' : 'bg-red-500/20'}`}>
            {isPass ? (
              <Shield className="w-16 h-16 text-green-500" />
            ) : (
              <ShieldAlert className="w-16 h-16 text-red-500" />
            )}
          </div>
          <div>
            <div className="flex items-center space-x-3">
              <h1 className="text-3xl font-bold text-white">Chimera V2 Advisory</h1>
              {isOverlay && <ExternalLink className="w-4 h-4 text-slate-500 hover:text-white cursor-pointer" />}
            </div>
            <p className={`text-lg ${isPass ? 'text-green-400' : 'text-red-400'}`}>
              Status: <span className="font-mono uppercase">{data?.overall_status}</span> — {data?.suite_code}
            </p>
            <div className="flex flex-col mt-2 text-xs text-slate-400 space-y-1">
              <p>Detected: <span className="text-indigo-400 font-mono">{context.appId}</span></p>
              <p className="line-clamp-1 italic">Focus: {context.windowTitle}</p>
              <p className="mt-1">Last Checked: {data?.timestamp && new Date(data.timestamp).toLocaleString()}</p>
            </div>
          </div>
        </div>
        <div className="flex items-center space-x-2">
          {isOverlay && (
            <button 
              onClick={() => setIsPinned(!isPinned)}
              className={`p-3 rounded-full transition-colors ${isPinned ? 'text-indigo-400 bg-indigo-500/10' : 'text-slate-400 hover:text-white hover:bg-slate-800'}`}
              title={isPinned ? 'Unpin Advisory' : 'Pin Advisory'}
            >
              {isPinned ? <Pin className="w-6 h-6" /> : <PinOff className="w-6 h-6" />}
            </button>
          )}
          <button 
            onClick={fetchData}
            className="p-3 hover:bg-gray-800 rounded-full transition-colors text-gray-400 hover:text-white"
            title="Refresh Status"
          >
            <RefreshCw className="w-6 h-6" />
          </button>
          {onDismiss && <button onClick={onDismiss} className="p-3 hover:bg-gray-800 rounded-full text-slate-400 hover:text-white"><X className="w-6 h-6" /></button>}
        </div>
      </div>

      {/* Warnings Section */}
      {data?.warnings && data.warnings.length > 0 && (
        <div className="p-4 bg-yellow-900/20 border border-yellow-500/50 rounded-lg space-y-2">
          <div className="flex items-center space-x-2 text-yellow-500">
            <AlertTriangle className="w-5 h-5" />
            <h3 className="font-bold">Contract Governance Warnings</h3>
          </div>
          <ul className="list-disc list-inside text-yellow-200/80 space-y-1">
            {data.warnings.map((warning, idx) => (
              <li key={idx}>{warning}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Validation Steps */}
      <div className="space-y-4">
        <h2 className="text-xl font-semibold text-gray-300 flex items-center space-x-2">
          <CheckCircle className="w-5 h-5" />
          <span>Validation Steps</span>
        </h2>
        <div className="grid gap-3">
          {data?.steps.map((step) => (
            <div 
              key={step.index} 
              className={`border rounded-lg overflow-hidden ${step.status === 'PASS' ? 'border-gray-800 bg-gray-900/40' : 'border-red-900/50 bg-red-900/5'}`}
            >
              <div 
                className="p-4 flex items-center justify-between cursor-pointer hover:bg-gray-800/50 transition-colors"
                onClick={() => toggleStep(step.index)}
              >
                <div className="flex items-center space-x-4">
                  {step.status === 'PASS' ? (
                    <CheckCircle className="w-5 h-5 text-green-500" />
                  ) : (
                    <XCircle className="w-5 h-5 text-red-500" />
                  )}
                  <span className="font-medium text-gray-200">{step.label}</span>
                </div>
                <div className="flex items-center space-x-3">
                  <span className={`text-xs font-mono px-2 py-0.5 rounded ${step.status === 'PASS' ? 'bg-green-900/30 text-green-400' : 'bg-red-900/30 text-red-400'}`}>
                    {step.code}
                  </span>
                  {expandedSteps[step.index] ? <ChevronDown className="w-4 h-4 text-gray-500" /> : <ChevronUp className="w-4 h-4 text-gray-500" />}
                </div>
              </div>
              {expandedSteps[step.index] && (
                <div className="p-4 border-t border-gray-800 bg-black/40 text-sm font-mono text-gray-400">
                  <p>Index: {step.index}</p>
                  <p>Result: {step.status}</p>
                  <p className="mt-2 italic text-gray-600">Additional metadata can be retrieved from the artifacts summary.</p>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Footer Info */}
      <div className="flex items-center justify-between text-gray-500 text-sm pt-4 border-t border-gray-800">
        <div className="flex items-center space-x-2">
          <FileText className="w-4 h-4" />
          <span>Artifacts: {data?.summary_md_path}</span>
        </div>
        <span>AAS Chimera Governance v2.0.0</span>
      </div>
    </div>
  );
};

export default ChimeraAdvisoryTab;
