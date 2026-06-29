'use client';

import { useState, useRef, DragEvent, ChangeEvent } from 'react';
import { Upload, CheckCircle, AlertCircle, Loader } from 'lucide-react';
import { api } from '@/lib/api';

interface FileUploadProps {
  onUploadSuccess: (fileId: number, filename: string, columns: Record<string, string>) => void;
}

export default function FileUpload({ onUploadSuccess }: FileUploadProps) {
  const [dragActive, setDragActive] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successFile, setSuccessFile] = useState<{ filename: string; rowCount: number } | null>(null);
  
  const inputRef = useRef<HTMLInputElement>(null);

  const handleDrag = (e: DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const processFile = async (file: File) => {
    setLoading(true);
    setError(null);
    setSuccessFile(null);
    try {
      const data = await api.uploadFile(file);
      setSuccessFile({
        filename: data.filename,
        rowCount: data.row_count,
      });
      onUploadSuccess(data.id, data.filename, data.columns);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'File upload failed';
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleDrop = (e: DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      processFile(e.dataTransfer.files[0]);
    }
  };

  const handleChange = (e: ChangeEvent<HTMLInputElement>) => {
    e.preventDefault();
    if (e.target.files && e.target.files[0]) {
      processFile(e.target.files[0]);
    }
  };

  const triggerInput = () => {
    inputRef.current?.click();
  };

  return (
    <div className="w-full">
      <div
        onDragEnter={handleDrag}
        onDragOver={handleDrag}
        onDragLeave={handleDrag}
        onDrop={handleDrop}
        onClick={triggerInput}
        className={`relative flex flex-col items-center justify-center p-6 border-2 border-dashed rounded-2xl cursor-pointer transition-all duration-200 min-h-[160px] ${
          dragActive 
            ? "border-cyan-400 bg-cyan-950/20" 
            : "border-slate-800 bg-slate-950/30 hover:border-slate-700 hover:bg-slate-900/10"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          className="hidden"
          accept=".csv,.xlsx,.xls"
          onChange={handleChange}
        />

        {loading ? (
          <div className="flex flex-col items-center space-y-3">
            <Loader className="w-10 h-10 text-cyan-400 animate-spin" />
            <p className="text-slate-300 text-sm font-medium">Analyzing data & creating tables...</p>
          </div>
        ) : successFile ? (
          <div className="flex flex-col items-center text-center space-y-2">
            <div className="p-3 bg-emerald-500/10 rounded-full border border-emerald-500/20">
              <CheckCircle className="w-8 h-8 text-emerald-400" />
            </div>
            <p className="text-slate-100 text-sm font-semibold truncate max-w-[220px]">
              {successFile.filename}
            </p>
            <p className="text-emerald-400 text-xs font-medium bg-emerald-950/40 px-3 py-1 rounded-full border border-emerald-500/10">
              {successFile.rowCount.toLocaleString()} rows ingested
            </p>
            <p className="text-slate-400 text-[10px] mt-1">Click or drag another to replace</p>
          </div>
        ) : (
          <div className="flex flex-col items-center text-center space-y-3">
            <div className="p-3 bg-slate-800/50 rounded-2xl border border-slate-700/20">
              <Upload className="w-6 h-6 text-cyan-400" />
            </div>
            <div className="space-y-1">
              <p className="text-slate-200 text-sm font-semibold">Upload CSV or Excel</p>
              <p className="text-slate-400 text-xs">Drag and drop, or click to browse</p>
            </div>
            <p className="text-slate-500 text-[10px] bg-slate-900/50 px-2 py-0.5 rounded border border-slate-800">
              Supports .csv, .xlsx, .xls
            </p>
          </div>
        )}
      </div>

      {error && (
        <div className="flex items-center space-x-2 mt-3 p-3 bg-rose-500/10 border border-rose-500/20 rounded-xl text-rose-400 text-xs">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          <span className="font-medium">{error}</span>
        </div>
      )}
    </div>
  );
}
