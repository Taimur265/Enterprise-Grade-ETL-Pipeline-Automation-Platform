import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000/api/v1';

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor to add auth token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor for token refresh
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;

      try {
        const refreshToken = localStorage.getItem('refreshToken');
        if (refreshToken) {
          const response = await axios.post(`${API_URL}/auth/refresh`, {
            refresh_token: refreshToken,
          });

          const { access_token, refresh_token } = response.data;
          localStorage.setItem('token', access_token);
          localStorage.setItem('refreshToken', refresh_token);

          originalRequest.headers.Authorization = `Bearer ${access_token}`;
          return api(originalRequest);
        }
      } catch (refreshError) {
        localStorage.removeItem('token');
        localStorage.removeItem('refreshToken');
        window.location.href = '/login';
      }
    }

    return Promise.reject(error);
  }
);

export default api;

// API service functions
export const pipelineService = {
  list: (params?: any) => api.get('/pipelines', { params }),
  get: (id: string) => api.get(`/pipelines/${id}`),
  create: (data: any) => api.post('/pipelines', data),
  update: (id: string, data: any) => api.put(`/pipelines/${id}`, data),
  delete: (id: string) => api.delete(`/pipelines/${id}`),
  run: (id: string, params?: any) => api.post(`/pipelines/${id}/run`, params),
  clone: (id: string, name: string) => api.post(`/pipelines/${id}/clone`, null, { params: { new_name: name } }),
};

export const connectionService = {
  list: (params?: any) => api.get('/connections', { params }),
  get: (id: string) => api.get(`/connections/${id}`),
  create: (data: any) => api.post('/connections', data),
  update: (id: string, data: any) => api.put(`/connections/${id}`, data),
  delete: (id: string) => api.delete(`/connections/${id}`),
  test: (id: string) => api.post(`/connections/${id}/test`),
  schema: (id: string) => api.get(`/connections/${id}/schema`),
};

export const executionService = {
  list: (params?: any) => api.get('/executions', { params }),
  get: (id: string) => api.get(`/executions/${id}`),
  logs: (id: string, params?: any) => api.get(`/executions/${id}/logs`, { params }),
  cancel: (id: string) => api.post(`/executions/${id}/cancel`),
  retry: (id: string) => api.post(`/executions/${id}/retry`),
};

export const scheduleService = {
  list: (params?: any) => api.get('/schedules', { params }),
  get: (id: string) => api.get(`/schedules/${id}`),
  create: (data: any) => api.post('/schedules', data),
  toggle: (id: string) => api.put(`/schedules/${id}/toggle`),
  delete: (id: string) => api.delete(`/schedules/${id}`),
  history: (id: string) => api.get(`/schedules/${id}/history`),
};

export const monitoringService = {
  dashboardSummary: () => api.get('/monitoring/dashboard/summary'),
  executionHistory: (days?: number) => api.get('/monitoring/dashboard/execution-history', { params: { days } }),
  pipelinePerformance: (limit?: number) => api.get('/monitoring/dashboard/pipeline-performance', { params: { limit } }),
  recentExecutions: (limit?: number) => api.get('/monitoring/dashboard/recent-executions', { params: { limit } }),
  systemHealth: () => api.get('/monitoring/system/health'),
};
