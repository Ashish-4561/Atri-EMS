import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  Building2,
  Layers,
  Lock,
  Mail,
  Phone,
  User,
} from "lucide-react";
import { ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";

export function RegisterOrganizationPage() {
  const { isAuthenticated, registerOrganization } = useAuth();
  const navigate = useNavigate();

  const [organizationName, setOrganizationName] = useState("");
  const [ownerName, setOwnerName] = useState("");
  const [businessEmail, setBusinessEmail] = useState("");
  const [phoneNumber, setPhoneNumber] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (
      !organizationName.trim() ||
      !ownerName.trim() ||
      !businessEmail.trim() ||
      !phoneNumber.trim() ||
      !password ||
      !confirmPassword
    ) {
      setError("Please fill in all required organization registration fields.");
      return;
    }

    if (password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }

    if (password !== confirmPassword) {
      setError("Password and confirm password do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await registerOrganization({
        organization_name: organizationName.trim(),
        owner_name: ownerName.trim(),
        business_email: businessEmail.trim(),
        phone_number: phoneNumber.trim(),
        password,
        confirm_password: confirmPassword,
      });
      navigate("/", { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Unable to reach the server. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F7F8F6] px-4 py-10">
      <div className="w-full max-w-lg rounded-xl border border-[#E8ECE9] bg-white p-8 shadow-xs">
        <div className="mb-6 flex flex-col items-center text-center">
          <Link
            to="/"
            className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-[#477A65]/10 text-[#477A65]"
          >
            <Layers className="h-6 w-6" />
          </Link>
          <h1 className="text-xl font-semibold text-[#252B28]">Create Your Atri EMS Organization</h1>
          <p className="mt-1 text-sm text-[#858D88]">
            Set up your company workspace and Super Admin owner account.
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="mb-4 flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <div>
            <label
              htmlFor="organization_name"
              className="mb-1.5 block text-sm font-medium text-[#252B28]"
            >
              Organization Name
            </label>
            <div className="relative">
              <Building2 className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#858D88]" />
              <input
                id="organization_name"
                type="text"
                value={organizationName}
                onChange={(e) => setOrganizationName(e.target.value)}
                placeholder="Acme Retail Pvt Ltd"
                className="w-full rounded-lg border border-[#E8ECE9] bg-white py-2.5 pr-3 pl-9 text-sm text-[#252B28] placeholder:text-[#858D88] focus:border-[#477A65] focus:outline-none"
                required
              />
            </div>
          </div>

          <div>
            <label htmlFor="owner_name" className="mb-1.5 block text-sm font-medium text-[#252B28]">
              Owner / Administrator Name
            </label>
            <div className="relative">
              <User className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#858D88]" />
              <input
                id="owner_name"
                type="text"
                value={ownerName}
                onChange={(e) => setOwnerName(e.target.value)}
                placeholder="Full name"
                className="w-full rounded-lg border border-[#E8ECE9] bg-white py-2.5 pr-3 pl-9 text-sm text-[#252B28] placeholder:text-[#858D88] focus:border-[#477A65] focus:outline-none"
                required
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="business_email"
                className="mb-1.5 block text-sm font-medium text-[#252B28]"
              >
                Business Email
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#858D88]" />
                <input
                  id="business_email"
                  type="email"
                  autoComplete="email"
                  value={businessEmail}
                  onChange={(e) => setBusinessEmail(e.target.value)}
                  placeholder="owner@company.com"
                  className="w-full rounded-lg border border-[#E8ECE9] bg-white py-2.5 pr-3 pl-9 text-sm text-[#252B28] placeholder:text-[#858D88] focus:border-[#477A65] focus:outline-none"
                  required
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="phone_number"
                className="mb-1.5 block text-sm font-medium text-[#252B28]"
              >
                Phone Number
              </label>
              <div className="relative">
                <Phone className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#858D88]" />
                <input
                  id="phone_number"
                  type="tel"
                  value={phoneNumber}
                  onChange={(e) => setPhoneNumber(e.target.value)}
                  placeholder="+91 98200 11223"
                  className="w-full rounded-lg border border-[#E8ECE9] bg-white py-2.5 pr-3 pl-9 text-sm text-[#252B28] placeholder:text-[#858D88] focus:border-[#477A65] focus:outline-none"
                  required
                />
              </div>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="password" className="mb-1.5 block text-sm font-medium text-[#252B28]">
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#858D88]" />
                <input
                  id="password"
                  type="password"
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Min 8 characters"
                  className="w-full rounded-lg border border-[#E8ECE9] bg-white py-2.5 pr-3 pl-9 text-sm text-[#252B28] placeholder:text-[#858D88] focus:border-[#477A65] focus:outline-none"
                  required
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="confirm_password"
                className="mb-1.5 block text-sm font-medium text-[#252B28]"
              >
                Confirm Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#858D88]" />
                <input
                  id="confirm_password"
                  type="password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Re-enter password"
                  className="w-full rounded-lg border border-[#E8ECE9] bg-white py-2.5 pr-3 pl-9 text-sm text-[#252B28] placeholder:text-[#858D88] focus:border-[#477A65] focus:outline-none"
                  required
                />
              </div>
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-[#477A65] px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#3b6755] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? "Creating Organization..." : "Create Organization & Workspace"}
          </button>
        </form>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-2 border-t border-[#E8ECE9] pt-4 text-xs text-[#858D88]">
          <span>
            Already registered?{" "}
            <Link to="/login" className="font-medium text-[#477A65] hover:underline">
              Sign in here
            </Link>
          </span>
          <Link to="/" className="hover:text-[#252B28]">
            Back to Atri EMS Home
          </Link>
        </div>
      </div>
    </div>
  );
}
