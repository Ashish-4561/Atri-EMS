export type RoleCode =
  | "super_admin"
  | "admin"
  | "branch_manager"
  | "department_manager"
  | "employee";

export interface RoleOut {
  id: string;
  code: RoleCode;
  name: string;
  description: string | null;
  hierarchy_level: number;
}

export interface SubscriptionPlanRef {
  id: string;
  code: string;
  name: string;
  max_branches: number | null;
  max_employees: number | null;
  max_users: number | null;
}

export interface OrganizationSummaryOut {
  id: string;
  name: string;
  slug: string;
  subscription_status: string;
  is_active: boolean;
  subscription_plan?: SubscriptionPlanRef | null;
}

export interface OrganizationProfileOut extends OrganizationSummaryOut {
  owner_name: string;
  business_email: string;
  phone_number: string;
  created_at: string;
  branch_count: number;
  employee_count: number;
  user_count: number;
}

export interface RegisterOrganizationPayload {
  organization_name: string;
  owner_name: string;
  business_email: string;
  phone_number: string;
  password: string;
  confirm_password: string;
}

export interface UserOut {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
  role: RoleOut;
  organization_id?: string;
  organization?: OrganizationSummaryOut;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserOut;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  app_name: string;
  environment: string;
  database: "connected" | "unavailable";
  timestamp: string;
}

export interface MessageResponse {
  message: string;
}
