import { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import type { RoleOut } from "../types/auth";

export function RolesPage() {
  const [roles, setRoles] = useState<RoleOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiClient
      .listRoles()
      .then((data) => {
        if (active) {
          setRoles(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof ApiError ? err.message : "Failed to load roles.");
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2.5">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#477A65]/10 text-[#477A65]">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <div>
          <h2 className="text-lg font-semibold text-[#252B28]">System Roles & Hierarchy</h2>
          <p className="text-sm text-[#858D88]">
            Backend-enforced access levels configured for your organization in Atri EMS.
          </p>
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
        {loading ? (
          <div className="p-6 text-sm text-[#858D88]">Loading roles...</div>
        ) : error ? (
          <div className="p-6 text-sm text-red-700">{error}</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#E8ECE9] bg-[#F7F8F6] text-xs font-medium tracking-wide text-[#858D88] uppercase">
                <tr>
                  <th className="px-5 py-3">Role Name</th>
                  <th className="px-5 py-3">Code</th>
                  <th className="px-5 py-3">Hierarchy</th>
                  <th className="px-5 py-3">Scope Description</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8ECE9]">
                {roles.map((role) => (
                  <tr key={role.id} className="hover:bg-[#F7F8F6]/50">
                    <td className="px-5 py-3.5 font-medium text-[#252B28]">{role.name}</td>
                    <td className="px-5 py-3.5">
                      <code className="rounded bg-[#F7F8F6] px-2 py-0.5 text-xs text-[#477A65]">
                        {role.code}
                      </code>
                    </td>
                    <td className="px-5 py-3.5 text-[#252B28]">{role.hierarchy_level}</td>
                    <td className="px-5 py-3.5 text-[#858D88]">
                      {role.description || "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
