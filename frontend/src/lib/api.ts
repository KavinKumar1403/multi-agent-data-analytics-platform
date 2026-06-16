const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

function getHeaders() {
  const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
  const headers: Record<string, string> = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
}

export const api = {
  // Authentication
  async register(username: string, password: string) {
    const res = await fetch(`${API_BASE_URL}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Registration failed' }));
      throw new Error(err.detail || 'Registration failed');
    }
    return res.json();
  },

  async login(username: string, password: string) {
    const formData = new URLSearchParams();
    formData.append('username', username);
    formData.append('password', password);

    const res = await fetch(`${API_BASE_URL}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: formData.toString(),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Login failed' }));
      throw new Error(err.detail || 'Incorrect username or password');
    }
    const data = await res.json();
    if (typeof window !== 'undefined') {
      localStorage.setItem('token', data.access_token);
    }
    return data;
  },

  async me() {
    const res = await fetch(`${API_BASE_URL}/api/auth/me`, {
      headers: getHeaders(),
    });
    if (!res.ok) {
      throw new Error('Unauthorized');
    }
    return res.json();
  },

  logout() {
    if (typeof window !== 'undefined') {
      localStorage.removeItem('token');
    }
  },

  // Files
  async uploadFile(file: File) {
    const formData = new FormData();
    formData.append('file', file);

    const res = await fetch(`${API_BASE_URL}/api/files/upload`, {
      method: 'POST',
      headers: getHeaders(),
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Upload failed' }));
      throw new Error(err.detail || 'Upload failed');
    }
    return res.json();
  },

  async listFiles() {
    const res = await fetch(`${API_BASE_URL}/api/files/list`, {
      headers: getHeaders(),
    });
    if (!res.ok) {
      throw new Error('Failed to fetch files');
    }
    return res.json();
  },

  async getFileSchema(fileId: number) {
    const res = await fetch(`${API_BASE_URL}/api/files/${fileId}/schema`, {
      headers: getHeaders(),
    });
    if (!res.ok) {
      throw new Error('Failed to fetch schema');
    }
    return res.json();
  },

  // Chat
  async queryPlatform(sessionId: string, fileId: number, query: string) {
    const res = await fetch(`${API_BASE_URL}/api/chat/query`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getHeaders(),
      },
      body: JSON.stringify({
        session_id: sessionId,
        file_id: fileId,
        user_query: query,
      }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Query execution failed' }));
      throw new Error(err.detail || 'Query execution failed');
    }
    return res.json();
  },

  async listSessions() {
    const res = await fetch(`${API_BASE_URL}/api/chat/sessions`, {
      headers: getHeaders(),
    });
    if (!res.ok) {
      throw new Error('Failed to fetch chat sessions');
    }
    return res.json();
  },

  async getSessionDetail(sessionId: string) {
    const res = await fetch(`${API_BASE_URL}/api/chat/sessions/${sessionId}`, {
      headers: getHeaders(),
    });
    if (!res.ok) {
      throw new Error('Failed to fetch session detail');
    }
    return res.json();
  },
};
