import type { RoleCode, RoleOut } from "./auth";

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface BranchRef {
  id: string;
  code: string;
  name: string;
  is_active: boolean;
}

export interface DepartmentRef {
  id: string;
  code: string;
  name: string;
  is_active: boolean;
}

export interface DesignationRef {
  id: string;
  code: string;
  name: string;
  is_active: boolean;
}

export interface EmployeeRef {
  id: string;
  employee_code: string;
  full_name: string;
  is_active: boolean;
}

export interface UserRef {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  role: RoleOut;
}

export interface BranchOut {
  id: string;
  code: string;
  name: string;
  city: string | null;
  state: string | null;
  address: string | null;
  phone: string | null;
  email: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface BranchPayload {
  code: string;
  name: string;
  city?: string | null;
  state?: string | null;
  address?: string | null;
  phone?: string | null;
  email?: string | null;
  is_active: boolean;
}

export interface DepartmentOut {
  id: string;
  code: string;
  name: string;
  description: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface DepartmentPayload {
  code: string;
  name: string;
  description?: string | null;
  is_active: boolean;
}

export interface DesignationOut {
  id: string;
  code: string;
  name: string;
  description: string | null;
  department_id: string | null;
  department: DepartmentRef | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface DesignationPayload {
  code: string;
  name: string;
  description?: string | null;
  department_id?: string | null;
  is_active: boolean;
}

export interface EmployeeOut {
  id: string;
  employee_code: string;
  full_name: string;
  email: string;
  phone: string | null;
  branch_id: string;
  department_id: string;
  designation_id: string;
  reporting_manager_id: string | null;
  user_id: string | null;
  date_of_joining: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  branch: BranchRef;
  department: DepartmentRef;
  designation: DesignationRef;
  reporting_manager: EmployeeRef | null;
  user: UserRef | null;
}

export interface EmployeePayload {
  employee_code: string;
  full_name: string;
  email: string;
  phone?: string | null;
  branch_id: string;
  department_id: string;
  designation_id: string;
  reporting_manager_id?: string | null;
  date_of_joining?: string | null;
  is_active: boolean;
}

export interface UserManageOut {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
  updated_at: string;
  role: RoleOut;
  employee: EmployeeRef | null;
  assigned_branches: BranchRef[];
}

export interface UserCreatePayload {
  email: string;
  full_name: string;
  password: string;
  role_code: RoleCode;
  is_active: boolean;
  employee_id?: string | null;
  branch_ids: string[];
}

export interface UserUpdatePayload {
  full_name?: string;
  role_code?: RoleCode;
  is_active?: boolean;
  employee_id?: string | null;
  unlink_employee?: boolean;
  branch_ids?: string[];
}

export interface ListQueryParams {
  search?: string;
  is_active?: boolean | "";
  page?: number;
  page_size?: number;
  branch_id?: string;
  department_id?: string;
  designation_id?: string;
  has_user_account?: boolean | "";
  role_code?: RoleCode | "";
}
