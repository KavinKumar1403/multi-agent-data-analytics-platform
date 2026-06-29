'use client';

import { useState, FormEvent } from 'react';
import { KeyRound, User, LogIn, UserPlus, AlertCircle, Loader } from 'lucide-react';
import { api } from '@/lib/api';

interface AuthFormProps {
  onAuthSuccess: () => void;
}

export default function AuthForm({ onAuthSuccess }: AuthFormProps) {
  const [isLogin, setIsLogin] = useState(true);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!username.trim() || !password.trim()) {
      setError('Please fill in all fields');
      return;
    }

    setLoading(true);
    setError(null);
    try {
      if (isLogin) {
        await api.login(username, password);
        onAuthSuccess();
      } else {
        await api.register(username, password);
        // Automatically login after successful registration
        await api.login(username, password);
        onAuthSuccess();
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Authentication failed';
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full max-w-md p-8 rounded-3xl bg-slate-900/60 backdrop-blur-xl border border-slate-800/80 shadow-2xl flex flex-col space-y-6">
      <div className="text-center space-y-2">
        <h1 className="text-3xl font-extrabold text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 to-indigo-500 tracking-tight">
          {isLogin ? 'Welcome Back' : 'Get Started'}
        </h1>
        <p className="text-slate-400 text-xs font-medium">
          {isLogin ? 'Sign in to access your data workspace' : 'Create an account to start analyzing your datasets'}
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-1">
          <label className="text-slate-300 text-xs font-semibold">Username</label>
          <div className="relative">
            <User className="absolute left-4 top-3.5 w-4 h-4 text-slate-500" />
            <input
              type="text"
              placeholder="Enter username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              disabled={loading}
              className="w-full pl-11 pr-4 py-3 bg-slate-950/40 border border-slate-800 rounded-2xl focus:border-cyan-500 focus:ring-1 focus:ring-cyan-500/20 text-slate-200 placeholder-slate-600 outline-none text-sm transition"
            />
          </div>
        </div>

        <div className="space-y-1">
          <label className="text-slate-300 text-xs font-semibold">Password</label>
          <div className="relative">
            <KeyRound className="absolute left-4 top-3.5 w-4 h-4 text-slate-500" />
            <input
              type="password"
              placeholder="Enter password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={loading}
              className="w-full pl-11 pr-4 py-3 bg-slate-950/40 border border-slate-800 rounded-2xl focus:border-cyan-500 focus:ring-1 focus:ring-cyan-500/20 text-slate-200 placeholder-slate-600 outline-none text-sm transition"
            />
          </div>
        </div>

        {error && (
          <div className="flex items-center space-x-2 p-3 bg-rose-500/10 border border-rose-500/20 rounded-2xl text-rose-400 text-xs">
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
            <span className="font-semibold">{error}</span>
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full py-3 bg-gradient-to-r from-cyan-500 to-indigo-600 text-white rounded-2xl text-sm font-semibold hover:opacity-95 active:scale-[0.99] transition shadow-lg shadow-cyan-500/10 flex items-center justify-center space-x-2"
        >
          {loading ? (
            <Loader className="w-5 h-5 animate-spin" />
          ) : isLogin ? (
            <>
              <LogIn className="w-4 h-4" />
              <span>Sign In</span>
            </>
          ) : (
            <>
              <UserPlus className="w-4 h-4" />
              <span>Create Account</span>
            </>
          )}
        </button>
      </form>

      <div className="text-center pt-2 border-t border-slate-800/40">
        <button
          type="button"
          onClick={() => {
            setIsLogin(!isLogin);
            setError(null);
          }}
          disabled={loading}
          className="text-xs text-cyan-400 font-semibold hover:underline"
        >
          {isLogin ? "Don't have an account? Sign Up" : 'Already have an account? Sign In'}
        </button>
      </div>
    </div>
  );
}
