import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Briefcase,
  CheckCircle2,
  CheckSquare,
  Clock,
  Database,
  Layers,
  Send,
  Shield,
  UserCheck,
  UserPlus,
} from "lucide-react";
import { Link } from "react-router-dom";
import { apiClient } from "../api/client";
import { PriorityBadge, TaskStatusBadge } from "../components/tasks/TaskBadges";
import { useAuth } from "../context/AuthContext";
import type { HealthResponse } from "../types/auth";
import type { ExecutionDashboardSummary } from "../types/tasks";

const COMPLETED_PHASE8_SUMMARY = {
  phase: "Phase 8",
  scope: "Local AI Assistant (Ollama), Final Integration & Testing",
};

export function OverviewPage() {
  const { user } = useAuth();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [summary, setSummary] = useState<ExecutionDashboardSummary | null>(null);

  useEffect(() => {
    let active = true;
    apiClient
      .getHealth()
      .then((data) => {
        if (active) {
          setHealth(data);
          setHealthError(null);
        }
      })
      .catch(() => {
        if (active) {
          setHealthError("Unable to reach backend health endpoint.");
        }
      });

    apiClient
      .getExecutionDashboard()
      .then((data) => {
        if (active) {
          setSummary(data);
        }
      })
      .catch(() => {
        // Optional summary fallback if request fails in isolated test environments.
      });

    return () => {
      active = false;
    };
  }, []);

  const isEmployeeView = summary?.is_employee_view ?? user?.role.code === "employee";
  const counts = summary?.counts;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#252B28]">Operations Portal Overview</h2>
          <p className="mt-1 text-sm text-[#858D88]">
            {isEmployeeView
              ? "Track your assigned tasks, execution progress, and verification status."
              : "Monitor team task execution, verification submissions, rejections, and delegations."}
          </p>
        </div>
        <Link
          to={isEmployeeView ? "/my-tasks" : "/tasks"}
          className="inline-flex items-center gap-2 rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755]"
        >
          <Briefcase className="h-4 w-4" />
          {isEmployeeView ? "Open My Tasks" : "Manage Tasks"}
        </Link>
      </div>

      {/* Session & Health Cards */}
      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium tracking-wide text-[#858D88] uppercase">
              Signed-in Account
            </span>
            <UserCheck className="h-4 w-4 text-[#477A65]" />
          </div>
          <p className="mt-3 text-base font-semibold text-[#252B28]">{user?.full_name}</p>
          <p className="mt-0.5 text-sm text-[#858D88]">{user?.email}</p>
        </div>

        <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium tracking-wide text-[#858D88] uppercase">
              Assigned Role
            </span>
            <Shield className="h-4 w-4 text-[#C5A45B]" />
          </div>
          <p className="mt-3 text-base font-semibold text-[#252B28]">{user?.role.name}</p>
          <p className="mt-0.5 text-sm text-[#858D88]">
            Hierarchy level {user?.role.hierarchy_level}
          </p>
        </div>

        <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium tracking-wide text-[#858D88] uppercase">
              Backend & Database
            </span>
            <Activity className="h-4 w-4 text-[#477A65]" />
          </div>
          {health ? (
            <>
              <div className="mt-3 flex items-center gap-2">
                <span
                  className={`inline-block h-2.5 w-2.5 rounded-full ${
                    health.status === "ok" ? "bg-[#477A65]" : "bg-[#C5A45B]"
                  }`}
                />
                <span className="text-base font-semibold text-[#252B28]">
                  {health.status === "ok" ? "API Operational" : "API Degraded"}
                </span>
              </div>
              <p className="mt-0.5 flex items-center gap-1.5 text-sm text-[#858D88]">
                <Database className="h-3.5 w-3.5" />
                <span>PostgreSQL: {health.database}</span>
              </p>
            </>
          ) : (
            <p className="mt-3 text-sm text-[#858D88]">
              {healthError || "Checking backend status..."}
            </p>
          )}
        </div>
      </div>

      {/* Role-Specific Task Execution Metrics */}
      {counts && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div className="rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#858D88]">
              <span>{isEmployeeView ? "My Assigned Tasks" : "Total Active Tasks"}</span>
              <CheckSquare className="h-4 w-4 text-[#477A65]" />
            </div>
            <p className="mt-2 text-2xl font-semibold text-[#252B28]">{counts.total_active}</p>
          </div>

          <div className="rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#858D88]">
              <span>Pending</span>
              <Clock className="h-4 w-4 text-[#858D88]" />
            </div>
            <p className="mt-2 text-2xl font-semibold text-[#252B28]">{counts.pending}</p>
          </div>

          <div className="rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#858D88]">
              <span>In Progress</span>
              <Activity className="h-4 w-4 text-[#C5A45B]" />
            </div>
            <p className="mt-2 text-2xl font-semibold text-[#252B28]">{counts.in_progress}</p>
          </div>

          <div className="rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#858D88]">
              <span>Submitted</span>
              <Send className="h-4 w-4 text-[#C5A45B]" />
            </div>
            <p className="mt-2 text-2xl font-semibold text-[#252B28]">
              {counts.submitted_for_verification}
            </p>
          </div>

          <div className="rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
            <div className="flex items-center justify-between text-xs text-[#858D88]">
              <span>{isEmployeeView ? "Rejected" : "Rejected / Delegated"}</span>
              {isEmployeeView ? (
                <AlertTriangle className="h-4 w-4 text-red-600" />
              ) : (
                <UserPlus className="h-4 w-4 text-[#477A65]" />
              )}
            </div>
            <p className="mt-2 text-2xl font-semibold text-[#252B28]">
              {isEmployeeView ? counts.rejected : `${counts.rejected} / ${counts.delegated}`}
            </p>
          </div>
        </div>
      )}

      {/* Attention Queue & Recent Activity */}
      {summary && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between border-b border-[#E8ECE9] pb-3">
              <h3 className="text-sm font-semibold text-[#252B28]">
                {isEmployeeView ? "Tasks Requiring Your Action" : "Verification & Attention Queue"}
              </h3>
              <Link
                to={isEmployeeView ? "/my-tasks" : "/verifications"}
                className="text-xs font-medium text-[#477A65] hover:underline"
              >
                {isEmployeeView ? "View all" : "Open Verification Queue"}
              </Link>
            </div>
            {summary.attention_tasks.length === 0 ? (
              <p className="py-6 text-center text-xs text-[#858D88]">
                No pending attention items right now.
              </p>
            ) : (
              <div className="mt-3 divide-y divide-[#E8ECE9]">
                {summary.attention_tasks.map((task) => (
                  <div key={task.id} className="flex items-center justify-between gap-3 py-2.5">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-[#252B28]">{task.title}</p>
                      <p className="text-xs text-[#858D88]">
                        {task.task_code} • {task.branch.name} • Due {task.due_date}
                      </p>
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <PriorityBadge priority={task.priority} />
                      <TaskStatusBadge status={task.status} />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
            <div className="border-b border-[#E8ECE9] pb-3">
              <h3 className="text-sm font-semibold text-[#252B28]">Recent Task Activity</h3>
            </div>
            {summary.recent_activities.length === 0 ? (
              <p className="py-6 text-center text-xs text-[#858D88]">
                No task execution activity recorded yet.
              </p>
            ) : (
              <div className="mt-3 divide-y divide-[#E8ECE9]">
                {summary.recent_activities.map((act) => (
                  <div key={act.id} className="py-2.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[#252B28]">
                        {act.task_code} — {act.task_title}
                      </span>
                      <span className="text-[#858D88]">
                        {new Date(act.created_at).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </span>
                    </div>
                    <p className="mt-0.5 text-[#252B28]">{act.description}</p>
                    {act.actor_name && (
                      <p className="mt-0.5 text-[11px] text-[#858D88]">By {act.actor_name}</p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Verification Decisions & Audit Feed (Phase 5) */}
      {summary && (
        <div className={`grid gap-6 ${!isEmployeeView ? "lg:grid-cols-2" : ""}`}>
          <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between border-b border-[#E8ECE9] pb-3">
              <h3 className="text-sm font-semibold text-[#252B28]">
                Recent Verification Decisions
              </h3>
              <Link
                to="/verification-history"
                className="text-xs font-medium text-[#477A65] hover:underline"
              >
                View history
              </Link>
            </div>
            {!summary.recent_verifications || summary.recent_verifications.length === 0 ? (
              <p className="py-6 text-center text-xs text-[#858D88]">
                No reviewed submissions recorded yet.
              </p>
            ) : (
              <div className="mt-3 divide-y divide-[#E8ECE9]">
                {summary.recent_verifications.map((ver) => (
                  <div key={ver.submission_id} className="flex items-center justify-between gap-3 py-2.5 text-xs">
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-[#252B28]">
                        {ver.task_code} — {ver.task_title}
                      </p>
                      <p className="text-[11px] text-[#858D88]">
                        Submission #{ver.submission_number} • {ver.branch.name}
                        {ver.reviewed_by_user ? ` • By ${ver.reviewed_by_user.full_name}` : ""}
                      </p>
                    </div>
                    <span
                      className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                        ver.review_status === "approved"
                          ? "bg-[#477A65]/15 text-[#477A65]"
                          : "bg-red-50 text-red-700"
                      }`}
                    >
                      {ver.review_status.replace(/_/g, " ")}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          {!isEmployeeView && (
            <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between border-b border-[#E8ECE9] pb-3">
                <h3 className="text-sm font-semibold text-[#252B28]">Recent Audit Trail</h3>
                <Link
                  to="/audit-logs"
                  className="text-xs font-medium text-[#477A65] hover:underline"
                >
                  Open Audit Logs
                </Link>
              </div>
              {!summary.recent_audit_logs || summary.recent_audit_logs.length === 0 ? (
                <p className="py-6 text-center text-xs text-[#858D88]">
                  No audit events logged yet.
                </p>
              ) : (
                <div className="mt-3 divide-y divide-[#E8ECE9]">
                  {summary.recent_audit_logs.map((entry) => (
                    <div key={entry.id} className="py-2.5 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="rounded bg-[#477A65]/10 px-1.5 py-0.5 font-mono text-[10px] font-medium text-[#477A65]">
                          {entry.event_type}
                        </span>
                        <span className="text-[11px] text-[#858D88]">
                          {new Date(entry.created_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </span>
                      </div>
                      <p className="mt-1 text-[#252B28]">{entry.description}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Roadmap */}
      <div className="rounded-xl border border-[#E8ECE9] bg-white p-6 shadow-xs">
        <div className="flex items-center gap-2">
          <Layers className="h-4 w-4 text-[#477A65]" />
          <h3 className="text-sm font-semibold text-[#252B28]">Implementation Roadmap</h3>
        </div>
        <div className="mt-4 divide-y divide-[#E8ECE9] rounded-lg border border-[#E8ECE9]">
          <div className="flex items-center justify-between px-4 py-3">
            <p className="text-sm font-medium text-[#252B28]">
              Phase 1–7: Core Ops, Checklists, Execution, Verification, FMS, MIS & Automation
            </p>
            <span className="inline-flex items-center gap-1 rounded-full bg-[#477A65]/10 px-2.5 py-1 text-xs font-medium text-[#477A65]">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Completed
            </span>
          </div>

          <div className="flex items-center justify-between bg-[#F7F8F6]/60 px-4 py-3">
            <div>
              <p className="text-sm font-medium text-[#252B28]">
                {COMPLETED_PHASE8_SUMMARY.phase}: {COMPLETED_PHASE8_SUMMARY.scope}
              </p>
              <p className="text-xs text-[#858D88]">
                Read-only local Ollama AI Assistant, conversation history, admin model diagnostics & full test suite
              </p>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full bg-[#477A65]/10 px-2.5 py-1 text-xs font-medium text-[#477A65]">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Active
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
