import { LogOut, Menu } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { NotificationBell } from "./NotificationBell";

interface TopBarProps {
  onOpenMobileNav: () => void;
}

export function TopBar({ onOpenMobileNav }: TopBarProps) {
  const { user, logout } = useAuth();

  return (
    <header className="flex h-16 items-center justify-between border-b border-[#E8ECE9] bg-white px-4 sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileNav}
          aria-label="Open navigation"
          className="rounded-lg border border-[#E8ECE9] p-2 text-[#252B28] hover:bg-[#F7F8F6] lg:hidden"
        >
          <Menu className="h-4 w-4" />
        </button>
        <div>
          <h1 className="text-sm font-semibold text-[#252B28] sm:text-base">
            {user?.organization?.name || "Atri EMS Workspace"}
          </h1>
          <p className="hidden text-xs text-[#858D88] sm:block">
            Atri EMS · Employee Management System
          </p>
        </div>
      </div>

      {user && (
        <div className="flex items-center gap-3">
          <NotificationBell />
          <div className="hidden text-right sm:block">
            <p className="text-sm font-medium text-[#252B28]">{user.full_name}</p>
            <p className="text-xs text-[#858D88]">{user.role.name}</p>
          </div>
          <span className="inline-flex items-center rounded-full border border-[#E8ECE9] bg-[#F7F8F6] px-2.5 py-1 text-xs font-medium text-[#477A65] sm:hidden">
            {user.role.name}
          </span>
          <button
            type="button"
            onClick={() => void logout()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#E8ECE9] bg-white px-3 py-1.5 text-xs font-medium text-[#252B28] transition-colors hover:bg-[#F7F8F6]"
          >
            <LogOut className="h-3.5 w-3.5 text-[#858D88]" />
            <span>Sign out</span>
          </button>
        </div>
      )}
    </header>
  );
}
