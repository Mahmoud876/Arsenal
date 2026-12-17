// Shapes match the backend in ../main.py (FastAPI).

// A category of equipment (e.g. "Rifle").
export interface ItemType {
  id: number;
  name: string;
  quantity: number; // items of this type currently in the armory
  total: number;    // all items of this type
  created_at: string;
}

// A single physical item, identified by its serial number.
export interface Item {
  serial_number: string;
  type_id: number;
  type_name: string;
  status: 'in' | 'out';
  holder_user_id: number | null;
  holder_name: string | null;
  taken_at: string | null;
  due_at: string | null;
  overdue: boolean;
  checked_out_seconds: number | null;
}

export interface User {
  id: number;
  username: string;
  full_name?: string | null;
  image_url?: string | null;
  has_face: boolean;
}

// quantity is -1 for a take and +1 for a return.
export interface Transaction {
  id: number;
  sku: string;
  type_id: number;
  type_name: string;
  user_id: number;
  user_name: string;
  quantity: number;
  note?: string | null;
  created_at: string;
}

export interface CreateUserRequest {
  username: string;
  full_name?: string;
}

export interface CreateTypeRequest {
  name: string;
}

export interface CreateItemRequest {
  serial_number: string;
  type_id: number;
}

export interface TransactionRequest {
  user_id: number;
  serial_number: string;
  note?: string;
}

export type CheckoutHours = 6 | 12;

export interface CheckoutRequest extends TransactionRequest {
  checkout_hours: CheckoutHours;
}
