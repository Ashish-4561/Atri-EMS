import {
  ArrowRight,
  BarChart3,
  Bot,
  Building2,
  CheckCircle2,
  ClipboardCheck,
  Layers,
  ShieldCheck,
  Workflow,
} from "lucide-react";
import { Link } from "react-router-dom";

const PLATFORM_FEATURES = [
  {
    icon: Building2,
    title: "Multi-Branch Organization Structure",
    description:
      "Manage branches, departments, designations, employees, and scoped user access cleanly in one unified workspace.",
  },
  {
    icon: ClipboardCheck,
    title: "Tasks, Sessions & Daily Checklists",
    description:
      "Assign priority tasks across configurable daily sessions, automate recurring schedules, and track daily checklists.",
  },
  {
    icon: Workflow,
    title: "FMS Workflows & Stage Forms",
    description:
      "Design repeatable multi-stage business processes with custom stage forms, SLA timers, and documented handoffs.",
  },
  {
    icon: ShieldCheck,
    title: "Verification & Immutable Audit Trail",
    description:
      "Enforce manager review queues, evidence attachments, self-approval protection, and sanitized audit logs.",
  },
  {
    icon: BarChart3,
    title: "MIS Analytics & Instant Exports",
    description:
      "Monitor KPIs, branch/department benchmarks, completion trends, and export reports to CSV, Excel, and PDF.",
  },
  {
    icon: Bot,
    title: "Automation & Local AI Assistant",
    description:
      "Automate deadline reminders and SLA escalations while querying read-only insights with a local AI assistant.",
  },
];

export function LandingPage() {
  return (
    <div className="min-h-screen bg-[#F7F8F6] text-[#252B28]">
      {/* Public Top Navigation */}
      <header className="border-b border-[#E8ECE9] bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#477A65]/10 text-[#477A65]">
              <Layers className="h-5 w-5" />
            </div>
            <div className="leading-tight">
              <p className="text-sm font-semibold text-[#252B28]">Atri EMS</p>
              <p className="text-[11px] font-medium tracking-wide text-[#C5A45B] uppercase">
                Employee Management System
              </p>
            </div>
          </Link>

          <nav className="flex items-center gap-3">
            <Link
              to="/login"
              className="rounded-lg border border-[#E8ECE9] bg-white px-4 py-2 text-sm font-medium text-[#252B28] transition-colors hover:bg-[#F7F8F6]"
            >
              Sign In
            </Link>
            <Link
              to="/register"
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[#3b6755]"
            >
              <span>Create Organization</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero Section */}
      <main>
        <section className="mx-auto max-w-6xl px-4 py-14 sm:px-6 sm:py-20">
          <div className="grid items-center gap-10 lg:grid-cols-12">
            <div className="space-y-6 lg:col-span-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-[#E8ECE9] bg-white px-3.5 py-1.5 text-xs font-medium text-[#477A65]">
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>Multi-Organization Employee &amp; Operations Platform</span>
              </div>

              <h1 className="text-3xl font-semibold tracking-tight text-[#252B28] sm:text-4xl">
                Run every branch, team, checklist, and workflow cleanly with Atri EMS.
              </h1>

              <p className="max-w-2xl text-base leading-relaxed text-[#858D88]">
                Atri EMS helps growing organizations structure their teams, assign accountable
                daily work, verify execution with evidence, track end-to-end workflows, and inspect
                management reports—isolated per company in one reliable workspace.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Link
                  to="/register"
                  className="inline-flex items-center gap-2 rounded-lg bg-[#477A65] px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#3b6755]"
                >
                  <span>Create Organization</span>
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  to="/login"
                  className="inline-flex items-center gap-2 rounded-lg border border-[#E8ECE9] bg-white px-5 py-2.5 text-sm font-medium text-[#252B28] transition-colors hover:bg-[#F7F8F6]"
                >
                  Sign In to Existing Account
                </Link>
              </div>
            </div>

            <div className="lg:col-span-5">
              <div className="rounded-xl border border-[#E8ECE9] bg-white p-6 shadow-xs">
                <p className="text-xs font-semibold tracking-wider text-[#C5A45B] uppercase">
                  Ready in Minutes
                </p>
                <h2 className="mt-2 text-lg font-semibold text-[#252B28]">
                  Launch your company workspace
                </h2>
                <ul className="mt-4 space-y-3 text-sm text-[#252B28]">
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#477A65]" />
                    <span>Dedicated, strictly isolated organization database workspace</span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#477A65]" />
                    <span>Owner account provisioned automatically with Super Admin control</span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#477A65]" />
                    <span>Pre-configured daily sessions, role hierarchy, and escalation rules</span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#477A65]" />
                    <span>Immediate access across desktop, tablet, and mobile browsers</span>
                  </li>
                </ul>
              </div>
            </div>
          </div>
        </section>

        {/* Features Grid */}
        <section className="border-t border-[#E8ECE9] bg-white py-14">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="max-w-2xl">
              <h2 className="text-xl font-semibold text-[#252B28]">
                Everything required to manage daily operations
              </h2>
              <p className="mt-1.5 text-sm text-[#858D88]">
                Built for multi-branch businesses, retail chains, offices, and service teams.
              </p>
            </div>

            <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {PLATFORM_FEATURES.map((item) => {
                const Icon = item.icon;
                return (
                  <div
                    key={item.title}
                    className="rounded-xl border border-[#E8ECE9] bg-[#F7F8F6]/60 p-5"
                  >
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#477A65]/10 text-[#477A65]">
                      <Icon className="h-5 w-5" />
                    </div>
                    <h3 className="mt-3 text-sm font-semibold text-[#252B28]">{item.title}</h3>
                    <p className="mt-1.5 text-xs leading-relaxed text-[#858D88]">
                      {item.description}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-[#E8ECE9] bg-[#F7F8F6] py-6">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 text-xs text-[#858D88] sm:px-6">
          <span>Atri EMS – Employee Management System</span>
          <div className="flex items-center gap-4">
            <Link to="/login" className="hover:text-[#252B28]">
              Login
            </Link>
            <Link to="/register" className="hover:text-[#252B28]">
              Create Organization
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
