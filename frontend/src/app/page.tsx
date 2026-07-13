'use client';

import { useState, useEffect, useRef } from 'react';
import { 
  Database, 
  MessageSquare, 
  Plus, 
  Send, 
  Download, 
  LogOut, 
  FileSpreadsheet, 
  Terminal, 
  TrendingUp, 
  ChevronRight,
  Info,
  Sparkles,
  BarChart2
} from 'lucide-react';
import dynamic from 'next/dynamic';
import { api } from '@/lib/api';
import AuthForm from '@/components/AuthForm';
import FileUpload from '@/components/FileUpload';

// Dynamically load PlotlyChart to disable SSR
const PlotlyChart = dynamic(() => import('@/components/PlotlyChart'), { ssr: false });

interface FileSchema {
  id: number;
  filename: string;
  table_name: string;
  columns: Record<string, string>;
  row_count: number;
}

interface Message {
  id: string;
  sender: 'user' | 'agent';
  content: string;
  sql_query?: string;
  plotly_spec?: string;
  report_path?: string;
  created_at: string;
}

interface Session {
  id: string;
  title: string;
  created_at: string;
}

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export default function Home() {
  const [isAuthenticated, setIsAuthenticated] = useState<boolean | null>(null);
  const [user, setUser] = useState<{ username: string } | null>(null);
  
  // Workspace states
  const [files, setFiles] = useState<FileSchema[]>([]);
  const [selectedFile, setSelectedFile] = useState<FileSchema | null>(null);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [currentSessionId, setCurrentSessionId] = useState<string>('');
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputText, setInputText] = useState('');
  
  // UI states
  const [isQuerying, setIsQuerying] = useState(false);
  const [queryError, setQueryError] = useState<string | null>(null);

  const chatEndRef = useRef<HTMLDivElement>(null);

  // 1. Check Auth state on load
  useEffect(() => {
    const checkAuth = async () => {
      const token = localStorage.getItem('token');
      if (!token) {
        setIsAuthenticated(false);
        return;
      }
      try {
        const userData = await api.me();
        setUser(userData);
        setIsAuthenticated(true);
      } catch {
        api.logout();
        setIsAuthenticated(false);
      }
    };
    checkAuth();
  }, []);

  // 2. Fetch workspace items when authenticated
  const loadFiles = async () => {
    try {
      const fileList = await api.listFiles();
      setFiles(fileList);
      if (fileList.length > 0 && !selectedFile) {
        setSelectedFile(fileList[0]);
      }
    } catch (err) {
      console.error('Failed to load files', err);
    }
  };

  const startNewSession = () => {
    const newId = crypto.randomUUID ? crypto.randomUUID() : `session-${Date.now()}`;
    setCurrentSessionId(newId);
    setMessages([]);
  };

  const loadSessionDetails = async (sessionId: string) => {
    setCurrentSessionId(sessionId);
    try {
      const sessionData = await api.getSessionDetail(sessionId);
      // Sort messages chronologically by timestamp
      const sortedMsgs = [...sessionData.messages].sort(
        (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime()
      );
      setMessages(sortedMsgs);
    } catch (err) {
      console.error('Failed to load session details', err);
    }
  };

  const loadSessions = async () => {
    try {
      const sessionList = await api.listSessions();
      setSessions(sessionList);
      if (sessionList.length > 0 && !currentSessionId) {
        loadSessionDetails(sessionList[0].id);
      } else if (sessionList.length === 0) {
        startNewSession();
      }
    } catch (err) {
      console.error('Failed to load sessions', err);
    }
  };

  // 2. Fetch workspace items when authenticated
  useEffect(() => {
    if (!isAuthenticated) return;
    // declare local wrappers to keep hook purity/ordering simple
    const run = async () => {
      await loadFiles();
      await loadSessions();
    };
    run();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated]);

  // 3. Scroll to bottom of chat
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isQuerying]);



  const handleUploadSuccess = (fileId: number, filename: string, columns: Record<string, string>) => {
    loadFiles();
    // Set as active
    setSelectedFile({
      id: fileId,
      filename,
      table_name: `data_${filename.toLowerCase().replace(/[^a-z0-9]/g, '_')}`,
      columns,
      row_count: 0 // Ingestion will fill this
    });
  };

  const handleLogout = () => {
    api.logout();
    setIsAuthenticated(false);
    setUser(null);
    setFiles([]);
    setSelectedFile(null);
    setSessions([]);
    setMessages([]);
    setCurrentSessionId('');
  };

  const downloadReport = async (reportPath: string) => {
    try {
      const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
      if (!token) {
        throw new Error('You must be signed in to download reports.');
      }

      const filename = reportPath.split('/').pop();
      if (!filename) {
        throw new Error('Invalid report path.');
      }

      const response = await fetch(`${API_BASE_URL}/api/reports/download/${filename}`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!response.ok) {
        const err = await response.json().catch(() => ({ detail: 'Failed to download report' }));
        throw new Error(err.detail || 'Failed to download report');
      }

      const blob = await response.blob();
      const objectUrl = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(objectUrl);
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Failed to download report';
      setQueryError(message);
    }
  };

  const submitQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim() || !selectedFile || isQuerying) return;

    const query = inputText;
    setInputText('');
    setQueryError(null);
    setIsQuerying(true);

    // Append local user message
    const tempUserMsg: Message = {
      id: `temp-${Date.now()}`,
      sender: 'user',
      content: query,
      created_at: new Date().toISOString()
    };
    setMessages(prev => [...prev, tempUserMsg]);

    try {
      const response = await api.queryPlatform(currentSessionId, selectedFile.id, query);
      
      // Update message list
      setMessages(prev => {
        // Remove temp and add actual
        const clean = prev.filter(m => m.id !== tempUserMsg.id);
        return [...clean, {
          id: response.id.toString(),
          sender: 'agent',
          content: response.content,
          sql_query: response.sql_query,
          plotly_spec: response.plotly_spec,
          report_path: response.report_path,
          created_at: response.created_at
        }];
      });

      // Reload sessions to update title if it was new
      loadSessions();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Error executing agent query';
      setQueryError(msg);
      setMessages(prev => prev.filter(m => m.id !== tempUserMsg.id));
    } finally {
      setIsQuerying(false);
    }
  };

  const parseMarkdown = (text: string) => {
    const parts = text.split(/(```[\s\S]*?```)/g);
    return parts.map((part, index) => {
      if (part.startsWith('```')) {
        const lines = part.split('\n');
        const code = lines.slice(1, -1).join('\n');
        return (
          <div key={index} className="my-3 rounded-xl overflow-hidden border border-slate-800 shadow-md">
            <div className="bg-slate-900 px-4 py-1.5 flex justify-between items-center border-b border-slate-800 text-[10px] text-slate-400 font-mono">
              <span>SQL QUERY</span>
            </div>
            <pre className="bg-slate-950/80 p-4 text-emerald-400 font-mono text-xs overflow-x-auto leading-relaxed">
              <code>{code}</code>
            </pre>
          </div>
        );
      }
      
      const inlineParts = part.split(/(\*\*.*?\*\*)/g);
      const content = inlineParts.map((subPart, subIndex) => {
        if (subPart.startsWith('**') && subPart.endsWith('**')) {
          return <strong key={subIndex} className="text-cyan-400 font-semibold">{subPart.slice(2, -2)}</strong>;
        }
        return subPart;
      });

      return (
        <p key={index} className="leading-relaxed mb-3 text-slate-300 text-sm whitespace-pre-line">
          {content}
        </p>
      );
    });
  };

  // Loading Screen
  if (isAuthenticated === null) {
    return (
      <div className="min-h-screen bg-[#070b13] flex items-center justify-center">
        <div className="flex flex-col items-center space-y-4">
          <div className="w-12 h-12 border-4 border-cyan-400/20 border-t-cyan-400 rounded-full animate-spin" />
          <p className="text-slate-400 text-sm font-semibold tracking-wide animate-pulse">Initializing Workspace...</p>
        </div>
      </div>
    );
  }

  // Auth Screen
  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-[#070b13] relative flex items-center justify-center p-4 overflow-hidden">
        {/* Glow circles */}
        <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-cyan-500/10 rounded-full blur-[100px] animate-pulse-glow" />
        <div className="absolute bottom-1/4 right-1/4 w-96 h-96 bg-indigo-500/10 rounded-full blur-[100px] animate-pulse-glow" />
        
        <div className="relative z-10 flex flex-col items-center space-y-8">
          <div className="flex items-center space-x-3">
            <div className="p-3 bg-cyan-500/10 border border-cyan-400/20 rounded-2xl">
              <Database className="w-8 h-8 text-cyan-400" />
            </div>
            <div>
              <h1 className="text-xl font-extrabold text-white tracking-wide">Antigravity</h1>
              <p className="text-[10px] text-slate-400 font-bold uppercase tracking-widest">Multi-Agent Intelligence</p>
            </div>
          </div>
          <AuthForm onAuthSuccess={() => setIsAuthenticated(true)} />
        </div>
      </div>
    );
  }

  // Dashboard Workspace
  return (
    <div className="min-h-screen bg-[#070b13] flex flex-col md:flex-row text-slate-200">
      
      {/* Sidebar Panel */}
      <aside className="w-full md:w-[320px] bg-slate-950/45 border-b md:border-b-0 md:border-r border-slate-900/80 flex flex-col flex-shrink-0 relative z-20">
        
        {/* Header Branding */}
        <div className="p-5 border-b border-slate-900 flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <Database className="w-6 h-6 text-cyan-400" />
            <div>
              <h2 className="text-sm font-extrabold text-white tracking-wide leading-none">Antigravity</h2>
              <span className="text-[9px] text-cyan-500 font-semibold tracking-wider uppercase">Analytics Engine</span>
            </div>
          </div>
          <button 
            onClick={handleLogout}
            title="Sign Out"
            className="p-2 text-slate-500 hover:text-slate-200 hover:bg-slate-900/60 rounded-xl transition"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>

        {/* Scrollable contents */}
        <div className="flex-1 overflow-y-auto p-4 space-y-6">
          
          {/* File Upload Zone */}
          <div className="space-y-2.5">
            <h3 className="text-[10px] font-bold text-slate-400 uppercase tracking-widest px-1">Import Dataset</h3>
            <FileUpload onUploadSuccess={handleUploadSuccess} />
          </div>

          {/* Dataset Selector */}
          {files.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-[10px] font-bold text-slate-400 uppercase tracking-widest px-1">Or Select Dataset</h3>
              <select
                value={selectedFile?.id || ''}
                onChange={async (e) => {
                  const file = files.find(f => f.id === Number(e.target.value));
                  if (file) {
                    setSelectedFile(file);
                  }
                }}
                className="w-full bg-slate-950/60 border border-slate-800 rounded-xl px-3 py-2 text-xs text-slate-300 outline-none focus:border-cyan-500 transition cursor-pointer"
              >
                {files.map(f => (
                  <option key={f.id} value={f.id} className="bg-slate-900 text-slate-300">
                    {f.filename} ({f.row_count} rows)
                  </option>
                ))}
              </select>
            </div>
          )}

          {/* Active Dataset Schema Schema Explorer */}
          {selectedFile && (
            <div className="glass-panel p-4 rounded-2xl space-y-3">
              <div className="flex items-center space-x-2 border-b border-slate-800/80 pb-2">
                <FileSpreadsheet className="w-4 h-4 text-cyan-400" />
                <span className="text-xs font-semibold text-slate-200 truncate max-w-[190px]">
                  {selectedFile.filename}
                </span>
              </div>
              <div className="space-y-1.5 max-h-[160px] overflow-y-auto pr-1">
                {Object.entries(selectedFile.columns).map(([col, type]) => (
                  <div key={col} className="flex justify-between items-center text-[10px] py-0.5 border-b border-slate-900/40">
                    <span className="font-mono text-slate-300 truncate max-w-[130px]">{col}</span>
                    <span className="text-slate-500 font-medium">{type}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Chat Sessions List */}
          <div className="space-y-2.5">
            <div className="flex items-center justify-between px-1">
              <h3 className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Chat History</h3>
              <button 
                onClick={startNewSession}
                className="p-1 bg-slate-900 hover:bg-slate-800 rounded-lg text-slate-400 hover:text-white transition"
                title="New Chat"
              >
                <Plus className="w-3.5 h-3.5" />
              </button>
            </div>
            <div className="space-y-1 max-h-[220px] overflow-y-auto pr-1">
              {sessions.map((s) => (
                <button
                  key={s.id}
                  onClick={() => loadSessionDetails(s.id)}
                  className={`w-full text-left p-2.5 rounded-xl text-xs flex items-center justify-between transition ${
                    currentSessionId === s.id
                      ? "bg-gradient-to-r from-cyan-950/30 to-indigo-950/20 text-cyan-400 border border-cyan-500/10"
                      : "text-slate-400 hover:text-slate-200 hover:bg-slate-900/30"
                  }`}
                >
                  <div className="flex items-center space-x-2 truncate">
                    <MessageSquare className="w-3.5 h-3.5 flex-shrink-0" />
                    <span className="truncate pr-2">{s.title}</span>
                  </div>
                  <ChevronRight className="w-3 h-3 text-slate-600 flex-shrink-0" />
                </button>
              ))}
              {sessions.length === 0 && (
                <p className="text-[10px] text-slate-600 text-center py-4">No active conversations</p>
              )}
            </div>
          </div>
        </div>

        {/* Footer profile info */}
        <div className="p-4 bg-slate-950/60 border-t border-slate-900 flex items-center space-x-3 text-xs">
          <div className="w-8 h-8 rounded-full bg-slate-800 border border-slate-700/50 flex items-center justify-center text-cyan-400 font-bold">
            {user?.username[0].toUpperCase()}
          </div>
          <div className="truncate">
            <p className="font-semibold text-slate-300 leading-none truncate">{user?.username}</p>
            <span className="text-[9px] text-slate-500 font-bold uppercase tracking-wider">Explorer Mode</span>
          </div>
        </div>
      </aside>

      {/* Main Workspace Panel */}
      <main className="flex-1 flex flex-col relative z-10 overflow-hidden h-[calc(100vh-60px)] md:h-screen">
        
        {/* Top Header Bar */}
        <header className="h-[60px] bg-slate-950/30 border-b border-slate-900 flex items-center justify-between px-6">
          <div className="flex items-center space-x-3">
            <span className="w-2.5 h-2.5 bg-emerald-500 rounded-full animate-pulse" />
            <span className="text-xs text-slate-400 font-medium">
              {selectedFile 
                ? `Active Dataset: ${selectedFile.filename}` 
                : 'Upload a dataset to start analysis'
              }
            </span>
          </div>
          
          <div className="flex items-center space-x-2">
            <span className="text-[10px] bg-slate-900 border border-slate-800 text-slate-400 px-3 py-1 rounded-full font-bold uppercase tracking-wider">
              Gemini & LangGraph Engine
            </span>
          </div>
        </header>

        {/* Chat Scroll Zone */}
        <section className="flex-1 overflow-y-auto p-6 space-y-6">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center max-w-xl mx-auto text-center space-y-6">
              <div className="p-4 bg-cyan-500/5 border border-cyan-500/10 rounded-3xl animate-bounce">
                <Sparkles className="w-10 h-10 text-cyan-400" />
              </div>
              <div className="space-y-2">
                <h1 className="text-2xl font-extrabold text-white tracking-tight">AI Data Analyst</h1>
                <p className="text-slate-400 text-xs leading-relaxed">
                  Upload a dataset, then type questions in natural language. The system orchestrates multiple specialized agents to write SQL, execute analysis, forecast trends, and render interactive visuals.
                </p>
              </div>

              {/* Sample Queries */}
              {selectedFile && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full pt-4">
                  <button 
                    onClick={() => setInputText("Show quarterly revenue trends and predict next quarter sales.")}
                    className="p-3 text-left rounded-2xl bg-slate-950/45 border border-slate-900 hover:border-slate-800 hover:bg-slate-900/20 text-xs transition space-y-1"
                  >
                    <div className="flex items-center space-x-1.5 font-bold text-cyan-400">
                      <TrendingUp className="w-3.5 h-3.5" />
                      <span>Forecast & Trends</span>
                    </div>
                    <p className="text-slate-400 font-medium">Predict next quarter sales from quarterly revenue trends.</p>
                  </button>

                  <button 
                    onClick={() => setInputText("What is the distribution of sales across different categories?")}
                    className="p-3 text-left rounded-2xl bg-slate-950/45 border border-slate-900 hover:border-slate-800 hover:bg-slate-900/20 text-xs transition space-y-1"
                  >
                    <div className="flex items-center space-x-1.5 font-bold text-cyan-400">
                      <BarChart2 className="w-3.5 h-3.5" />
                      <span>Categorical Analysis</span>
                    </div>
                    <p className="text-slate-400 font-medium">Analyze distribution of metric categories.</p>
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="max-w-4xl mx-auto space-y-6">
              {messages.map((msg) => (
                <div 
                  key={msg.id} 
                  className={`flex flex-col space-y-2 ${msg.sender === 'user' ? 'items-end' : 'items-start'}`}
                >
                  <div className="flex items-center space-x-2 text-[10px] text-slate-500 px-1 font-semibold">
                    <span>{msg.sender === 'user' ? 'You' : 'Gemini Core'}</span>
                    <span>•</span>
                    <span>{new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                  </div>
                  
                  <div className={`max-w-[85%] p-5 rounded-3xl ${
                    msg.sender === 'user'
                      ? 'bg-gradient-to-r from-cyan-600 to-indigo-600 text-white shadow-lg shadow-indigo-950/20 rounded-tr-none'
                      : 'bg-slate-950/60 border border-slate-900/80 rounded-tl-none'
                  }`}>
                    {msg.sender === 'user' ? (
                      <p className="text-sm whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                    ) : (
                      <div className="space-y-4">
                        <div className="text-sm font-medium">{parseMarkdown(msg.content)}</div>
                        
                        {/* Render Plotly specs */}
                        {msg.plotly_spec && (
                          <div className="pt-2">
                            <PlotlyChart specString={msg.plotly_spec} />
                          </div>
                        )}

                        {/* Download Reports Button */}
                        {msg.report_path && (
                          <div className="flex flex-wrap gap-2 pt-2">
                            <button
                              type="button"
                              onClick={() => downloadReport(msg.report_path!)}
                              className="px-4 py-2 bg-gradient-to-r from-cyan-500/10 to-indigo-600/10 hover:from-cyan-500/20 hover:to-indigo-600/20 border border-cyan-500/20 text-cyan-400 rounded-xl text-xs font-semibold flex items-center space-x-2 transition"
                            >
                              <Download className="w-3.5 h-3.5" />
                              <span>Download PDF Report</span>
                            </button>
                            <a
                              href={`${API_BASE_URL}/static/reports/${msg.report_path.split('/').pop()?.replace('.pdf', '.html')}`}
                              target="_blank"
                              rel="noreferrer"
                              className="px-4 py-2 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-300 rounded-xl text-xs font-semibold flex items-center space-x-2 transition"
                            >
                              <Terminal className="w-3.5 h-3.5" />
                              <span>View Interactive HTML Dashboard</span>
                            </a>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              ))}

              {/* In-progress Query Loader */}
              {isQuerying && (
                <div className="flex flex-col items-start space-y-2">
                  <div className="flex items-center space-x-2 text-[10px] text-slate-500 px-1 font-semibold">
                    <span>Gemini Core</span>
                    <span>•</span>
                    <span className="animate-pulse">Thinking...</span>
                  </div>
                  <div className="bg-slate-950/60 border border-slate-900/80 p-5 rounded-3xl rounded-tl-none flex items-center space-x-3 max-w-[280px]">
                    <div className="w-4 h-4 border-2 border-cyan-400/20 border-t-cyan-400 rounded-full animate-spin" />
                    <span className="text-xs text-slate-300 font-medium">Orchestrating agent workflow...</span>
                  </div>
                </div>
              )}

              {/* Query Error */}
              {queryError && (
                <div className="p-4 bg-rose-500/10 border border-rose-500/20 rounded-2xl text-rose-400 text-xs font-medium flex items-center space-x-2">
                  <Info className="w-4 h-4 flex-shrink-0" />
                  <span>{queryError}</span>
                </div>
              )}
            </div>
          )}
          <div ref={chatEndRef} />
        </section>

        {/* Bottom Chat Input Form */}
        <footer className="p-6 bg-slate-950/10 border-t border-slate-900">
          <div className="max-w-4xl mx-auto">
            {!selectedFile ? (
              <div className="flex items-center justify-center p-3 bg-amber-500/10 border border-amber-500/20 rounded-2xl text-amber-400 text-xs font-semibold space-x-2">
                <Info className="w-4 h-4" />
                <span>Please upload a dataset in the sidebar first to enable querying.</span>
              </div>
            ) : (
              <form onSubmit={submitQuery} className="relative">
                <input
                  type="text"
                  placeholder={`Query dataset "${selectedFile.filename}" (e.g. "show quarterly revenue and forecast next quarter")`}
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  disabled={isQuerying}
                  className="w-full bg-slate-950/60 border border-slate-800 rounded-2xl pl-5 pr-14 py-4 focus:border-cyan-500 focus:ring-1 focus:ring-cyan-500/20 text-slate-200 placeholder-slate-500 outline-none text-sm transition"
                />
                <button
                  type="submit"
                  disabled={!inputText.trim() || isQuerying}
                  className="absolute right-3.5 top-3 p-2.5 bg-gradient-to-r from-cyan-500 to-indigo-600 text-white rounded-xl hover:opacity-90 disabled:opacity-40 disabled:hover:opacity-40 transition shadow"
                >
                  <Send className="w-4 h-4" />
                </button>
              </form>
            )}
          </div>
        </footer>
      </main>
    </div>
  );
}
