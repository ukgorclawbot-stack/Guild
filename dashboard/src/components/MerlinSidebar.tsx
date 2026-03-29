import React, { useEffect, useState, useMemo, useRef } from 'react';
import { listen } from '@tauri-apps/api/event';
import { Pin, PinOff, Send, Sparkles, X } from 'lucide-react';
import { WindowManager } from '../services/WindowManager';

interface ChatMessage {
  id: string;
  role: 'user' | 'merlin';
  content: string;
  timestamp: number;
}

/**
 * MerlinSidebar provides a ghost-like, semi-transparent slide-out 
 * interface for the Merlin Agent.
 * 
 * Design Inspiration: Overwolf Sidebar & VS Code Sidebar.
 */
const MerlinSidebar: React.FC = () => {
  const initialContext = useMemo(() => {
    const params = new URLSearchParams(window.location.search);
    return {
      appId: params.get('app_id') || 'Unknown',
      windowTitle: params.get('window_title') || 'Unknown focus'
    };
  }, []);

  const [context, setContext] = useState(initialContext);
  const [isPinned, setIsPinned] = useState(false);
  const [input, setInput] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome-msg',
      role: 'merlin',
      content: "I'm observing your active environment. Would you like a context summary?",
      timestamp: Date.now()
    }
  ]);
  
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // For transparent windows, we need to ensure the body background is also transparent
    document.body.style.backgroundColor = 'transparent';

    // Listen for context updates from the main window/backend
    const unlisten = listen<{ app_id: string; window_title: string }>('aas://window-context-update', (event) => {
      setContext({
        appId: event.payload.app_id,
        windowTitle: event.payload.window_title
      });
    });

    return () => {
      document.body.style.backgroundColor = '';
      unlisten.then(fn => fn());
    };
  }, []);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        WindowManager.dismiss('merlin-sidebar');
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Notify main window of pin state changes
  useEffect(() => {
    import('@tauri-apps/api/event').then(({ emit }) => {
      emit('aas://window-pin-update', { label: 'merlin-sidebar', isPinned });
    });
  }, [isPinned]);

  const handleSendMessage = (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!input.trim()) return;

    const newMsg: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: input,
      timestamp: Date.now()
    };

    setMessages(prev => [...prev, newMsg]);
    setInput('');
    setIsTyping(true);

    // Simulate AI response
    setTimeout(() => {
      setMessages(prev => [...prev, {
        id: (Date.now() + 1).toString(),
        role: 'merlin',
        content: `I've analyzed your request regarding "${newMsg.content}". Initiating cross-repository context search...`,
        timestamp: Date.now()
      }]);
      setIsTyping(false);
    }, 1500);
  };

  const handleClose = () => {
    WindowManager.dismiss('merlin-sidebar');
  };

  return (
    <div className="h-screen w-full flex flex-col bg-slate-950/85 border-l border-indigo-500/40 backdrop-blur-2xl shadow-2xl animate-in slide-in-from-right duration-300">
      {/* Header (Draggable) */}
      <div 
        data-tauri-drag-region 
        className="p-3 border-b border-indigo-500/20 flex items-center justify-between bg-black/40 cursor-move"
      >
        <div className="flex items-center space-x-2 pointer-events-none">
          <Sparkles className="text-indigo-400" size={14} />
          <h2 className="font-bold text-indigo-300 uppercase tracking-widest text-[11px] select-none">Merlin Node</h2>
        </div>
        <div className="flex items-center gap-1 z-10">
          <button 
            onClick={() => setIsPinned(!isPinned)}
            className={`p-1.5 rounded transition-all ${isPinned ? 'text-indigo-300 bg-indigo-500/20' : 'text-slate-500 hover:text-slate-300 hover:bg-slate-800/50'}`}
            title={isPinned ? 'Unpin Sidebar' : 'Pin Sidebar'}
          >
            {isPinned ? <Pin size={12} /> : <PinOff size={12} />}
          </button>
          <button 
            onClick={handleClose}
            className="p-1.5 rounded text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 transition-all"
            title="Close"
          >
            <X size={14} />
          </button>
        </div>
      </div>

      {/* Context Bar */}
      <div className="px-3 py-2 bg-indigo-950/20 border-b border-indigo-500/10 text-[10px] flex items-center gap-2">
        <span className="flex h-2 w-2 relative">
          <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-indigo-400 opacity-75"></span>
          <span className="relative inline-flex rounded-full h-2 w-2 bg-indigo-500"></span>
        </span>
        <span className="text-slate-400 uppercase tracking-wider font-semibold">Live Context:</span>
        <span className="text-indigo-300 truncate flex-1">{context.appId} - {context.windowTitle}</span>
      </div>

      {/* Content Area / Chat History */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 scrollbar-hide flex flex-col">
        {messages.map((msg) => (
          <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[85%] rounded-xl p-3 text-xs leading-relaxed ${
              msg.role === 'user' 
                ? 'bg-indigo-600/30 border border-indigo-500/30 text-indigo-100 rounded-tr-sm' 
                : 'bg-slate-800/40 border border-slate-700/50 text-slate-200 rounded-tl-sm shadow-[0_0_15px_rgba(0,0,0,0.2)]'
            }`}>
              {msg.role === 'merlin' && (
                <div className="flex items-center gap-1.5 mb-1.5 opacity-60">
                  <Sparkles size={10} />
                  <span className="text-[9px] uppercase tracking-widest font-bold">Merlin</span>
                </div>
              )}
              {msg.content}
            </div>
          </div>
        ))}
        
        {isTyping && (
          <div className="flex justify-start">
            <div className="bg-slate-800/40 border border-slate-700/50 rounded-xl rounded-tl-sm p-3 flex gap-1">
              <span className="w-1.5 h-1.5 bg-indigo-500 rounded-full animate-bounce [animation-delay:-0.3s]"></span>
              <span className="w-1.5 h-1.5 bg-indigo-500 rounded-full animate-bounce [animation-delay:-0.15s]"></span>
              <span className="w-1.5 h-1.5 bg-indigo-500 rounded-full animate-bounce"></span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Footer / Input */}
      <div className="p-3 bg-black/60 border-t border-indigo-500/20 backdrop-blur-xl">
        <form onSubmit={handleSendMessage} className="relative flex items-center">
          <input 
            type="text" 
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Instruct Merlin..." 
            className="flex-1 bg-slate-900/80 border border-slate-700/50 rounded-lg pl-3 pr-10 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500/60 focus:ring-1 focus:ring-indigo-500/30 transition-all shadow-inner"
          />
          <button 
            type="submit"
            disabled={!input.trim() || isTyping}
            className="absolute right-1 p-1.5 text-indigo-400 hover:text-indigo-300 disabled:opacity-30 disabled:hover:text-indigo-400 transition-colors bg-indigo-500/10 hover:bg-indigo-500/20 rounded-md"
          >
            <Send size={14} />
          </button>
        </form>
        <div className="flex justify-between items-center mt-2 px-1">
          <p className="text-[8px] text-slate-500 uppercase tracking-widest font-semibold">Marionette V1.0</p>
          <p className="text-[8px] text-slate-500">Press <kbd className="px-1 py-0.5 rounded bg-slate-800 border border-slate-700 mx-0.5">ESC</kbd> to dismiss</p>
        </div>
      </div>
    </div>
  );
};

export default MerlinSidebar;
