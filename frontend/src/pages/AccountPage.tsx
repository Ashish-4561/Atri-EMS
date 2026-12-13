import { useState, type FormEvent } from "react";
import { CheckCircle2, KeyRound, AlertCircle } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { useAuth } from "../context/AuthContext";

export function AccountPage() {
  const { user } = useAuth();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleChangePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setStatusMessage(null);
    setErrorMessage(null);

    if (newPassword.length < 8) {
      setErrorMessage("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setErrorMessage("New password and confirmation do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const result = await apiClient.changePassword(currentPassword, newPassword);
      setStatusMessage(result.message);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "Failed to update password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <div className="rounded-xl border border-[#E8ECE9] bg-white p-6 shadow-xs">
        <h2 className="text-base font-semibold text-[#252B28]">Profile Summary</h2>
        <p className="mt-1 text-sm text-[#858D88]">
          Account details and assigned role metadata.
        </p>

        <dl className="mt-5 space-y-3 text-sm">
          <div className="flex justify-between border-b border-[#E8ECE9] pb-2.5">
            <dt className="text-[#858D88]">Full Name</dt>
            <dd className="font-medium text-[#252B28]">{user?.full_name}</dd>
          </div>
          <div className="flex justify-between border-b border-[#E8ECE9] pb-2.5">
            <dt className="text-[#858D88]">Email</dt>
            <dd className="font-medium text-[#252B28]">{user?.email}</dd>
          </div>
          <div className="flex justify-between border-b border-[#E8ECE9] pb-2.5">
            <dt className="text-[#858D88]">Role</dt>
            <dd className="font-medium text-[#477A65]">{user?.role.name}</dd>
          </div>
          <div className="flex justify-between">
            <dt className="text-[#858D88]">Account Status</dt>
            <dd className="font-medium text-[#252B28]">
              {user?.is_active ? "Active" : "Inactive"}
            </dd>
          </div>
        </dl>
      </div>

      <div className="rounded-xl border border-[#E8ECE9] bg-white p-6 shadow-xs">
        <div className="flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-[#477A65]" />
          <h2 className="text-base font-semibold text-[#252B28]">Change Password</h2>
        </div>
        <p className="mt-1 text-sm text-[#858D88]">
          Updating your password revokes all existing refresh sessions.
        </p>

        {statusMessage && (
          <div className="mt-4 flex items-center gap-2 rounded-lg border border-[#477A65]/30 bg-[#477A65]/10 px-3.5 py-2.5 text-sm text-[#477A65]">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{statusMessage}</span>
          </div>
        )}

        {errorMessage && (
          <div className="mt-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        <form onSubmit={handleChangePassword} className="mt-4 space-y-4">
          <div>
            <label htmlFor="currentPassword" className="mb-1 block text-sm font-medium text-[#252B28]">
              Current Password
            </label>
            <input
              id="currentPassword"
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm text-[#252B28] focus:border-[#477A65] focus:outline-none"
              required
            />
          </div>

          <div>
            <label htmlFor="newPassword" className="mb-1 block text-sm font-medium text-[#252B28]">
              New Password
            </label>
            <input
              id="newPassword"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm text-[#252B28] focus:border-[#477A65] focus:outline-none"
              required
            />
          </div>

          <div>
            <label htmlFor="confirmPassword" className="mb-1 block text-sm font-medium text-[#252B28]">
              Confirm New Password
            </label>
            <input
              id="confirmPassword"
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm text-[#252B28] focus:border-[#477A65] focus:outline-none"
              required
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[#3b6755] disabled:opacity-60"
          >
            {submitting ? "Updating..." : "Update Password"}
          </button>
        </form>
      </div>
    </div>
  );
}
