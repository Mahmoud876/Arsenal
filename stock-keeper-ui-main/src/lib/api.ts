import type {
  Item,
  ItemType,
  User,
  Transaction,
  CreateUserRequest,
  CreateTypeRequest,
  CreateItemRequest,
  CheckoutRequest,
  TransactionRequest,
} from '@/types/inventory';

// Default to the API port on the same host as this page.
// That way the UI also works when opened from another PC on the network.
const API_BASE_URL =
  import.meta.env.VITE_API_URL || `${window.location.protocol}//${window.location.hostname}:${import.meta.env.VITE_API_PORT || '8000'}`;

const TOKEN_KEY = 'arsenal_token';
export const AUTH_EVENT = 'arsenal-auth-changed';
export const INVENTORY_REFRESH_MS = 3000;

export const auth = {
  getToken: () => localStorage.getItem(TOKEN_KEY),
  isLoggedIn: () => !!localStorage.getItem(TOKEN_KEY),
  setToken(token: string) {
    localStorage.setItem(TOKEN_KEY, token);
    window.dispatchEvent(new Event(AUTH_EVENT));
  },
  logout() {
    localStorage.removeItem(TOKEN_KEY);
    window.dispatchEvent(new Event(AUTH_EVENT));
  },
};

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = auth.getToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set('Content-Type', 'application/json');

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  } catch {
    throw new Error(`Cannot reach the server at ${API_BASE_URL}. Is the backend running?`);
  }

  if (response.status === 401 && path !== '/login') {
    auth.logout(); // session expired: back to the login page
    throw new Error('Your session has expired. Please log in again.');
  }
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: `HTTP ${response.status}` }));
    const detail = Array.isArray(error.detail)
      ? error.detail.map((d: { msg?: string }) => d.msg).join(', ')
      : error.detail;
    throw new Error(detail || `HTTP ${response.status}`);
  }
  return response.json();
}

const json = (body: unknown) => JSON.stringify(body);

export const api = {
  // Public: tells whether the backend wants a login (AUTH_REQUIRED in the backend .env).
  health: () => request<{ status: string; auth_required: boolean }>('/health'),

  async login(username: string, password: string): Promise<void> {
    const res = await request<{ token: string }>('/login', { method: 'POST', body: json({ username, password }) });
    auth.setToken(res.token);
  },

  // Types
  getTypes: () => request<ItemType[]>('/types'),
  createType: (data: CreateTypeRequest) =>
    request<{ id: number; name: string; quantity: number }>('/types', { method: 'POST', body: json(data) }),
  deleteType: (id: number) => request<{ deleted: number }>(`/types/${id}`, { method: 'DELETE' }),

  // Items
  getItems: () => request<Item[]>('/items'),
  createItem: (data: CreateItemRequest) =>
    request<{ serial_number: string; type_id: number; type_name: string; new_type_quantity: number }>(
      '/items', { method: 'POST', body: json(data) }
    ),
  deleteItem: (serial: string) =>
    request<{ deleted: string }>(`/items/${encodeURIComponent(serial)}`, { method: 'DELETE' }),

  // Users
  getUsers: () => request<User[]>('/users'),
  createUserWithPhoto(data: CreateUserRequest, file: File) {
    const formData = new FormData();
    formData.append('username', data.username);
    if (data.full_name) formData.append('full_name', data.full_name);
    formData.append('file', file);
    return request<{ id: number; username: string; image_url: string; has_face: boolean }>(
      '/users/with_photo', { method: 'POST', body: formData }
    );
  },
  updateUser: (id: number, data: { full_name?: string | null }) =>
    request<User>(`/users/${id}`, { method: 'PATCH', body: json(data) }),
  deleteUser: (id: number) => request<{ deleted: number }>(`/users/${id}`, { method: 'DELETE' }),
  uploadUserImage(userId: number, file: File, fullName?: string | null) {
    const formData = new FormData();
    formData.append('file', file);
    if (fullName !== undefined) {
      formData.append('update_name', 'true');
      formData.append('full_name', fullName ?? '');
    }
    return request<{ user_id: number; image_url: string; has_face: boolean }>(
      `/users/${userId}/upload_reference`, { method: 'POST', body: formData }
    );
  },

  // Transactions
  getTransactions: (limit: number = 100) => request<Transaction[]>(`/transactions?limit=${limit}`),
  takeItem: (data: CheckoutRequest) => request<Transaction>('/take', { method: 'POST', body: json(data) }),
  returnItem: (data: TransactionRequest) => request<Transaction>('/return', { method: 'POST', body: json(data) }),
};
