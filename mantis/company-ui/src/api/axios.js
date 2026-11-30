import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000',
  timeout: 45000,
});

export function errorMessage(error, fallback) {
  const detail = error.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map(item => item.msg).join(' ');
  return fallback;
}

export function documentUrl(document, page) {
  try {
    const url = document.external_url
      ? new URL(document.external_url)
      : new URL('/' + document.file_path.split('/').map(encodeURIComponent).join('/'), api.defaults.baseURL);
    if (!['http:', 'https:'].includes(url.protocol)) return undefined;
    if (page) url.hash = `page=${page}`;
    return url.href;
  } catch {
    return undefined;
  }
}

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('company_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export default api;
