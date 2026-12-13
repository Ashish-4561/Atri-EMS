import {
  Award,
  BarChart3,
  Bell,
  Bot,
  Briefcase,
  Building2,
  CheckSquare,
  ClipboardCheck,
  Clock,
  Cpu,
  FileText,
  FolderTree,
  History,
  Layers,
  LayoutDashboard,
  ShieldCheck,
  UserCog,
  Users,
  Workflow,
  X,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import type { RoleCode } from "../../types/auth";

interface NavItem {
  to: string;
  label: string;
  icon: typeof LayoutDashboard;
  allowedRoles?: RoleCode[];
}

interface NavSection {
  title: string;
  items: NavItem[];
}

const NAV_SECTIONS: NavSection[] = [
  {
    title: "Workspace",
    items: [
      {
        to: "/",
        label: "Overview",
        icon: LayoutDashboard,
      },
    ],
  },
  {
    title: "Operations",
    items: [
      {
        to: "/my-tasks",
        label: "My Tasks",
        icon: Briefcase,
      },
      {
        to: "/tasks",
        label: "Tasks",
        icon: CheckSquare,
      },
      {
        to: "/checklists",
        label: "Daily Checklists",
        icon: ClipboardCheck,
      },
      {
        to: "/fms",
        label: "FMS Workflows",
        icon: Workflow,
      },
      {
        to: "/verifications",
        label: "Verification Queue",
        icon: ShieldCheck,
        allowedRoles: ["super_admin", "admin", "branch_manager", "department_manager"],
      },
      {
        to: "/verification-history",
        label: "Verification History",
        icon: History,
      },
      {
        to: "/reports",
        label: "Reports & MIS",
        icon: BarChart3,
      },
      {
        to: "/notifications",
        label: "Notifications",
        icon: Bell,
      },
      {
        to: "/ai-assistant",
        label: "AI Assistant",
        icon: Bot,
      },
    ],
  },
  {
    title: "Organization",
    items: [
      {
        to: "/branches",
        label: "Branches",
        icon: Building2,
      },
      {
        to: "/departments",
        label: "Departments",
        icon: FolderTree,
      },
      {
        to: "/designations",
        label: "Designations",
        icon: Award,
      },
      {
        to: "/employees",
        label: "Employees",
        icon: Users,
      },
    ],
  },
  {
    title: "Administration",
    items: [
      {
        to: "/sessions",
        label: "Task Sessions",
        icon: Clock,
        allowedRoles: ["super_admin", "admin"],
      },
      {
        to: "/users",
        label: "User Management",
        icon: UserCog,
        allowedRoles: ["super_admin", "admin"],
      },
      {
        to: "/audit-logs",
        label: "Audit Logs",
        icon: FileText,
        allowedRoles: ["super_admin", "admin", "branch_manager", "department_manager"],
      },
      {
        to: "/automation",
        label: "Automation & Jobs",
        icon: Cpu,
        allowedRoles: ["super_admin", "admin", "branch_manager", "department_manager"],
      },
      {
        to: "/ai-settings",
        label: "AI Configuration",
        icon: Bot,
        allowedRoles: ["super_admin", "admin"],
      },
      {
        to: "/roles",
        label: "Roles & Access",
        icon: ShieldCheck,
        allowedRoles: ["super_admin", "admin"],
      },
      {
        to: "/account",
        label: "Account & Security",
        icon: UserCog,
      },
    ],
  },
];

interface SidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({ mobileOpen, onCloseMobile }: SidebarProps) {
  const { user, hasRole } = useAuth();

  const navContent = (
    <div className="flex h-full flex-col border-r border-[#E8ECE9] bg-white">
      <div className="flex h-16 items-center justify-between border-b border-[#E8ECE9] px-5">
        <div className="flex min-w-0 items-center gap-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#477A65]/10 text-[#477A65]">
            <Layers className="h-5 w-5" />
          </div>
          <div className="min-w-0 leading-tight">
            <p className="truncate text-sm font-semibold text-[#252B28]">
              {user?.organization?.name || "Workspace"}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close navigation"
          className="rounded-lg p-1.5 text-[#858D88] hover:bg-[#F7F8F6] lg:hidden"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-4 overflow-y-auto p-3" aria-label="Primary navigation">
        {NAV_SECTIONS.map((section) => {
          const visibleItems = section.items.filter(
            (item) => !item.allowedRoles || hasRole(...item.allowedRoles)
          );
          if (visibleItems.length === 0) {
            return null;
          }
          return (
            <div key={section.title} className="space-y-1">
              <p className="px-3 pb-1 pt-1 text-[11px] font-medium tracking-wider text-[#858D88] uppercase">
                {section.title}
              </p>
              {visibleItems.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    onClick={onCloseMobile}
                    className={({ isActive }) =>
                      `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                        isActive
                          ? "bg-[#477A65]/10 text-[#477A65]"
                          : "text-[#252B28] hover:bg-[#F7F8F6]"
                      }`
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          );
        })}
      </nav>

      <div className="border-t border-[#E8ECE9] p-4">
        <div className="rounded-lg bg-[#F7F8F6] p-3">
          <p className="text-xs font-medium text-[#252B28]">Phase 4 Active</p>
          <p className="mt-0.5 text-[11px] text-[#858D88]">
            Task execution, delegation & timeline.
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden w-64 shrink-0 lg:block">{navContent}</aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#252B28]/20"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-50 w-64 max-w-[80vw] shadow-md">{navContent}</aside>
        </div>
      )}
    </>
  );
}
