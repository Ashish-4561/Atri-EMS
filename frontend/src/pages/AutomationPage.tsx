import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Cpu,
  History,
  Mail,
  Play,
  Plus,
  ShieldAlert,
} from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { Modal } from "../components/ui/Modal";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import { useAuth } from "../context/AuthContext";
import type { RoleCode } from "../types/auth";
import type {
  AutomationJobOut,
  AutomationJobRunOut,
  EmailDeliveryLogOut,
  EscalationEventOut,
  EscalationRuleOut,
  EscalationTriggerType,
  SmtpStatusOut,
} from "../types/automation";

type AutoTab = "jobs" | "runs" | "escalations" | "email";

interface AutomationPageProps {
  initialTab?: AutoTab;
}

export function AutomationPage({ initialTab = "jobs" }: AutomationPageProps) {
  const { hasRole } = useAuth();
  const isAdmin = hasRole("super_admin", "admin");

  const [tab, setTab] = useState<AutoTab>(isAdmin ? initialTab : "escalations");
  const [jobs, setJobs] = useState<AutomationJobOut[]>([]);
  const [smtp, setSmtp] = useState<SmtpStatusOut | null>(null);
  const [runs, setRuns] = useState<AutomationJobRunOut[]>([]);
  const [runsTotal, setRunsTotal] = useState(0);
  const [runsTotalPages, setRunsTotalPages] = useState(1);
  const [runsPage, setRunsPage] = useState(1);
  const [runStatusFilter, setRunStatusFilter] = useState("");

  const [rules, setRules] = useState<EscalationRuleOut[]>([]);
  const [events, setEvents] = useState<EscalationEventOut[]>([]);
  const [eventsTotal, setEventsTotal] = useState(0);
  const [eventsPages, setEventsPages] = useState(1);
  const [eventsPage, setEventsPage] = useState(1);

  const [emailLogs, setEmailLogs] = useState<EmailDeliveryLogOut[]>([]);
  const [emailTotal, setEmailTotal] = useState(0);
  const [emailPages, setEmailPages] = useState(1);
  const [emailPage, setEmailPage] = useState(1);

  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [ruleModalOpen, setRuleModalOpen] = useState(false);
  const [ruleCode, setRuleCode] = useState("");
  const [ruleName, setRuleName] = useState("");
  const [ruleTrigger, setRuleTrigger] = useState<EscalationTriggerType>("overdue_task");
  const [ruleDelay, setRuleDelay] = useState(4);
  const [ruleRole, setRuleRole] = useState<RoleCode>("branch_manager");

  useEffect(() => {
    setTab(isAdmin ? initialTab : "escalations");
  }, [initialTab, isAdmin]);

  const loadJobsAndSmtp = useCallback(async () => {
    if (!isAdmin) return;
    try {
      const [j, s] = await Promise.all([
        apiClient.listAutomationJobs(),
        apiClient.getSmtpStatus(),
      ]);
      setJobs(j);
      setSmtp(s);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load automation jobs.");
    }
  }, [isAdmin]);

  const loadRuns = useCallback(async () => {
    if (!isAdmin) return;
    try {
      const res = await apiClient.listAutomationJobRuns({
        status: runStatusFilter || undefined,
        page: runsPage,
        page_size: 15,
      });
      setRuns(res.items);
      setRunsTotal(res.total);
      setRunsTotalPages(Math.max(1, res.total_pages));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load job run history.");
    }
  }, [isAdmin, runStatusFilter, runsPage]);

  const loadEscalations = useCallback(async () => {
    try {
      const [r, ev] = await Promise.all([
        apiClient.listEscalationRules(),
        apiClient.listEscalationEvents({ page: eventsPage, page_size: 15 }),
      ]);
      setRules(r);
      setEvents(ev.items);
      setEventsTotal(ev.total);
      setEventsPages(Math.max(1, ev.total_pages));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load escalations.");
    }
  }, [eventsPage]);

  const loadEmailLogs = useCallback(async () => {
    if (!isAdmin) return;
    try {
      const res = await apiClient.listEmailLogs({ page: emailPage, page_size: 15 });
      setEmailLogs(res.items);
      setEmailTotal(res.total);
      setEmailPages(Math.max(1, res.total_pages));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load email delivery logs.");
    }
  }, [emailPage, isAdmin]);

  useEffect(() => {
    if (tab === "jobs") void loadJobsAndSmtp();
    if (tab === "runs") void loadRuns();
    if (tab === "escalations") void loadEscalations();
    if (tab === "email") void loadEmailLogs();
  }, [loadEmailLogs, loadEscalations, loadJobsAndSmtp, loadRuns, tab]);

  async function handleToggleJob(job: AutomationJobOut) {
    setBusyKey(job.job_key);
    setError(null);
    try {
      const updated = await apiClient.updateAutomationJob(job.job_key, {
        is_enabled: !job.is_enabled,
      });
      setJobs((prev) => prev.map((j) => (j.job_key === job.job_key ? updated : j)));
      setBanner(`${updated.name} ${updated.is_enabled ? "enabled" : "disabled"}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update job.");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleUpdateInterval(job: AutomationJobOut, intervalMinutes: number) {
    setBusyKey(job.job_key);
    try {
      const updated = await apiClient.updateAutomationJob(job.job_key, {
        interval_minutes: Math.max(1, intervalMinutes),
      });
      setJobs((prev) => prev.map((j) => (j.job_key === job.job_key ? updated : j)));
      setBanner(`Updated schedule interval for ${updated.name}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update interval.");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleRunNow(job: AutomationJobOut) {
    setBusyKey(job.job_key);
    setError(null);
    setBanner(null);
    try {
      const run = await apiClient.triggerAutomationJob(job.job_key);
      setBanner(`${job.name}: ${run.summary_message || run.status}`);
      await loadJobsAndSmtp();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to execute automation job.");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleCreateRule(e: FormEvent) {
    e.preventDefault();
    try {
      await apiClient.createEscalationRule({
        code: ruleCode,
        name: ruleName,
        trigger_type: ruleTrigger,
        delay_hours: ruleDelay,
        target_role_code: ruleRole,
        is_active: true,
      });
      setRuleModalOpen(false);
      setRuleCode("");
      setRuleName("");
      await loadEscalations();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create escalation rule.");
    }
  }

  async function handleEventStatus(id: string, status: "acknowledged" | "resolved") {
    try {
      await apiClient.updateEscalationEventStatus(id, status);
      await loadEscalations();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update escalation status.");
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Cpu}
        title="Automation & Escalations"
        subtitle="Configure automated task/checklist schedules, deadline reminders, SLA escalation policies, and execution audit trails."
      />

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-[#E8ECE9] pb-3">
        {isAdmin && (
          <>
            <button
              type="button"
              onClick={() => setTab("jobs")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium ${
                tab === "jobs"
                  ? "bg-[#477A65] text-white"
                  : "border border-[#E8ECE9] bg-white text-[#252B28]"
              }`}
            >
              <Clock className="h-3.5 w-3.5" />
              Jobs & Schedules
            </button>
            <button
              type="button"
              onClick={() => setTab("runs")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium ${
                tab === "runs"
                  ? "bg-[#477A65] text-white"
                  : "border border-[#E8ECE9] bg-white text-[#252B28]"
              }`}
            >
              <History className="h-3.5 w-3.5" />
              Execution History
            </button>
          </>
        )}
        <button
          type="button"
          onClick={() => setTab("escalations")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium ${
            tab === "escalations"
              ? "bg-[#477A65] text-white"
              : "border border-[#E8ECE9] bg-white text-[#252B28]"
          }`}
        >
          <ShieldAlert className="h-3.5 w-3.5" />
          Escalations
        </button>
        {isAdmin && (
          <button
            type="button"
            onClick={() => setTab("email")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium ${
              tab === "email"
                ? "bg-[#477A65] text-white"
                : "border border-[#E8ECE9] bg-white text-[#252B28]"
            }`}
          >
            <Mail className="h-3.5 w-3.5" />
            Email Delivery Logs
          </button>
        )}
      </div>

      {banner && (
        <div className="rounded-xl border border-[#477A65]/30 bg-[#477A65]/10 px-4 py-3 text-xs text-[#477A65]">
          {banner}
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
          {error}
        </div>
      )}

      {/* TAB 1: JOBS & SCHEDULES */}
      {tab === "jobs" && isAdmin && (
        <div className="space-y-4">
          {smtp && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E8ECE9] bg-white px-4 py-3 text-xs shadow-xs">
              <span>
                Business Timezone: <strong className="text-[#477A65]">{smtp.business_timezone}</strong>{" "}
                • Background Scheduler:{" "}
                <strong>{smtp.scheduler_enabled ? "Active (PG Advisory Locked)" : "Paused"}</strong>
              </span>
              <span>
                Email Channel (SMTP):{" "}
                <strong className={smtp.configured ? "text-[#477A65]" : "text-[#858D88]"}>
                  {smtp.configured ? `Configured (${smtp.smtp_host})` : "Disabled (In-App Only)"}
                </strong>
              </span>
            </div>
          )}

          <div className="grid gap-4 md:grid-cols-2">
            {jobs.map((job) => (
              <div
                key={job.job_key}
                className="flex flex-col justify-between rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs"
              >
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-mono text-[11px] text-[#477A65]">{job.job_key}</p>
                      <h3 className="text-sm font-semibold text-[#252B28]">{job.name}</h3>
                    </div>
                    <button
                      type="button"
                      disabled={busyKey === job.job_key}
                      onClick={() => void handleToggleJob(job)}
                      className={`rounded-full px-3 py-1 text-[11px] font-medium ${
                        job.is_enabled
                          ? "bg-[#477A65]/15 text-[#477A65]"
                          : "bg-[#E8ECE9] text-[#858D88]"
                      }`}
                    >
                      {job.is_enabled ? "Enabled" : "Disabled"}
                    </button>
                  </div>
                  {job.description && <p className="text-xs text-[#858D88]">{job.description}</p>}

                  <dl className="grid grid-cols-2 gap-2 pt-2 text-[11px]">
                    <div className="rounded-lg bg-[#F7F8F6] p-2.5">
                      <dt className="text-[#858D88]">Last Run / Status</dt>
                      <dd className="mt-0.5 font-medium text-[#252B28]">
                        {job.last_run_at ? new Date(job.last_run_at).toLocaleString() : "Never"}{" "}
                        ({job.last_status || "idle"})
                      </dd>
                    </div>
                    <div className="rounded-lg bg-[#F7F8F6] p-2.5">
                      <dt className="text-[#858D88]">Next Run ({job.timezone_name})</dt>
                      <dd className="mt-0.5 font-medium text-[#252B28]">
                        {job.next_run_at ? new Date(job.next_run_at).toLocaleString() : "Paused / Manual"}
                      </dd>
                    </div>
                  </dl>
                  {job.last_error && (
                    <p className="rounded bg-red-50 p-2 text-[11px] text-red-700">
                      Last Error: {job.last_error}
                    </p>
                  )}
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[#E8ECE9] pt-3 text-xs">
                  <label className="flex items-center gap-1.5 text-[#858D88]">
                    <span>Every</span>
                    <input
                      type="number"
                      min={1}
                      defaultValue={job.interval_minutes}
                      onBlur={(e) => {
                        const val = Number(e.target.value);
                        if (val >= 1 && val !== job.interval_minutes) {
                          void handleUpdateInterval(job, val);
                        }
                      }}
                      className="w-16 rounded border border-[#E8ECE9] px-2 py-1 text-xs text-[#252B28]"
                    />
                    <span>min</span>
                  </label>
                  <button
                    type="button"
                    disabled={busyKey === job.job_key}
                    onClick={() => void handleRunNow(job)}
                    className="inline-flex items-center gap-1 rounded-lg bg-[#477A65] px-3 py-1.5 font-medium text-white hover:bg-[#3b6755] disabled:opacity-50"
                  >
                    <Play className="h-3.5 w-3.5" />
                    {busyKey === job.job_key ? "Running..." : "Run Now"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 2: EXECUTION HISTORY */}
      {tab === "runs" && isAdmin && (
        <div className="space-y-4">
          <div className="flex items-center gap-3 rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
            <select
              aria-label="Filter runs by status"
              value={runStatusFilter}
              onChange={(e) => {
                setRunStatusFilter(e.target.value);
                setRunsPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
            >
              <option value="">All Run Statuses</option>
              <option value="success">Success</option>
              <option value="failed">Failed</option>
              <option value="skipped_locked">Skipped (Locked)</option>
              <option value="running">Running</option>
            </select>
          </div>

          <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
                <thead className="bg-[#F7F8F6] text-[11px] font-semibold text-[#858D88] uppercase">
                  <tr>
                    <th className="px-4 py-3">Job</th>
                    <th className="px-4 py-3">Trigger</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Items / Alerts</th>
                    <th className="px-4 py-3">Started At</th>
                    <th className="px-4 py-3">Summary</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8ECE9]">
                  {runs.map((r) => (
                    <tr key={r.id}>
                      <td className="px-4 py-3 font-mono font-medium text-[#252B28]">{r.job_key}</td>
                      <td className="px-4 py-3 capitalize">
                        {r.triggered_by}
                        {r.triggered_by_user ? ` (${r.triggered_by_user.full_name})` : ""}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                            r.status === "success"
                              ? "bg-[#477A65]/15 text-[#477A65]"
                              : r.status === "failed"
                              ? "bg-red-50 text-red-700"
                              : "bg-amber-50 text-amber-800"
                          }`}
                        >
                          {r.status}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        {r.items_processed} / {r.notifications_sent}
                      </td>
                      <td className="px-4 py-3 text-[#858D88]">
                        {new Date(r.started_at).toLocaleString()}
                      </td>
                      <td className="max-w-md px-4 py-3 text-[#252B28]">
                        {r.error_detail || r.summary_message || "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={runsPage}
              pageSize={15}
              total={runsTotal}
              totalPages={runsTotalPages}
              onPageChange={setRunsPage}
            />
          </div>
        </div>
      )}

      {/* TAB 3: ESCALATIONS */}
      {tab === "escalations" && (
        <div className="space-y-6">
          <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-[#252B28]">SLA Escalation Policies</h3>
              {isAdmin && (
                <button
                  type="button"
                  onClick={() => setRuleModalOpen(true)}
                  className="inline-flex items-center gap-1 rounded-lg bg-[#477A65] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#3b6755]"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Escalation Rule
                </button>
              )}
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
                <thead className="bg-[#F7F8F6] text-[11px] font-semibold text-[#858D88] uppercase">
                  <tr>
                    <th className="px-3 py-2">Code & Rule</th>
                    <th className="px-3 py-2">Trigger</th>
                    <th className="px-3 py-2">Delay</th>
                    <th className="px-3 py-2">Target Recipient</th>
                    <th className="px-3 py-2">State</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8ECE9]">
                  {rules.map((r) => (
                    <tr key={r.id}>
                      <td className="px-3 py-2.5">
                        <p className="font-semibold text-[#252B28]">{r.name}</p>
                        <p className="font-mono text-[10px] text-[#858D88]">{r.code}</p>
                      </td>
                      <td className="px-3 py-2.5">{r.trigger_type.replace(/_/g, " ")}</td>
                      <td className="px-3 py-2.5">{r.delay_hours}h</td>
                      <td className="px-3 py-2.5">
                        {r.target_user?.full_name || r.target_role_code || "Branch Manager"}
                      </td>
                      <td className="px-3 py-2.5">
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${
                            r.is_active
                              ? "bg-[#477A65]/15 text-[#477A65]"
                              : "bg-[#E8ECE9] text-[#858D88]"
                          }`}
                        >
                          {r.is_active ? "Active" : "Paused"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
            <div className="border-b border-[#E8ECE9] px-5 py-3">
              <h3 className="text-sm font-semibold text-[#252B28]">Recorded Escalation Events</h3>
            </div>
            <div className="divide-y divide-[#E8ECE9]">
              {events.length === 0 ? (
                <p className="p-6 text-center text-xs text-[#858D88]">
                  No SLA escalations triggered yet.
                </p>
              ) : (
                events.map((ev) => (
                  <div key={ev.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 text-xs">
                    <div>
                      <div className="flex items-center gap-2">
                        <AlertTriangle className="h-3.5 w-3.5 text-red-600" />
                        <span className="font-semibold text-[#252B28]">{ev.summary}</span>
                      </div>
                      <p className="mt-0.5 text-[11px] text-[#858D88]">
                        {new Date(ev.escalated_at).toLocaleString()}
                        {ev.notified_user ? ` • Notified ${ev.notified_user.full_name}` : ""} • Status:{" "}
                        <strong className="uppercase">{ev.status}</strong>
                      </p>
                    </div>
                    {ev.status !== "resolved" && (
                      <div className="flex gap-1.5">
                        {ev.status === "open" && (
                          <button
                            type="button"
                            onClick={() => void handleEventStatus(ev.id, "acknowledged")}
                            className="rounded border border-[#E8ECE9] px-2.5 py-1 text-[11px] font-medium hover:bg-[#F7F8F6]"
                          >
                            Acknowledge
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => void handleEventStatus(ev.id, "resolved")}
                          className="inline-flex items-center gap-1 rounded bg-[#477A65] px-2.5 py-1 text-[11px] font-medium text-white"
                        >
                          <CheckCircle2 className="h-3 w-3" />
                          Resolve
                        </button>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
            <Pagination
              page={eventsPage}
              pageSize={15}
              total={eventsTotal}
              totalPages={eventsPages}
              onPageChange={setEventsPage}
            />
          </div>
        </div>
      )}

      {/* TAB 4: EMAIL LOGS */}
      {tab === "email" && isAdmin && (
        <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
              <thead className="bg-[#F7F8F6] text-[11px] font-semibold text-[#858D88] uppercase">
                <tr>
                  <th className="px-4 py-3">Recipient</th>
                  <th className="px-4 py-3">Template / Subject</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8ECE9]">
                {emailLogs.map((log) => (
                  <tr key={log.id}>
                    <td className="px-4 py-3">{log.recipient_email}</td>
                    <td className="px-4 py-3">
                      <p className="font-medium text-[#252B28]">{log.subject}</p>
                      <p className="font-mono text-[10px] text-[#858D88]">{log.template_key}</p>
                    </td>
                    <td className="px-4 py-3">{log.status}</td>
                    <td className="px-4 py-3 text-[#858D88]">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination
            page={emailPage}
            pageSize={15}
            total={emailTotal}
            totalPages={emailPages}
            onPageChange={setEmailPage}
          />
        </div>
      )}

      {/* Create Escalation Rule Modal */}
      <Modal
        open={ruleModalOpen}
        onClose={() => setRuleModalOpen(false)}
        title="New Escalation Rule"
        subtitle="Automatically alert designated managers on SLA breaches."
        maxWidthClass="max-w-md"
      >
        <form onSubmit={(e) => void handleCreateRule(e)} className="space-y-3 text-xs">
          <input
            type="text"
            required
            value={ruleCode}
            onChange={(e) => setRuleCode(e.target.value)}
            placeholder="Rule code (e.g. ESC-VIP-TASK)"
            className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2"
          />
          <input
            type="text"
            required
            value={ruleName}
            onChange={(e) => setRuleName(e.target.value)}
            placeholder="Rule name"
            className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2"
          />
          <select
            value={ruleTrigger}
            onChange={(e) => setRuleTrigger(e.target.value as EscalationTriggerType)}
            className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2"
          >
            <option value="overdue_task">Overdue Employee Task</option>
            <option value="pending_verification">Pending Verification SLA Breach</option>
            <option value="overdue_checklist">Overdue Daily Checklist</option>
            <option value="overdue_fms_stage">Overdue FMS Stage</option>
          </select>
          <input
            type="number"
            min={0}
            value={ruleDelay}
            onChange={(e) => setRuleDelay(Number(e.target.value) || 0)}
            placeholder="Delay hours"
            className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2"
          />
          <select
            value={ruleRole}
            onChange={(e) => setRuleRole(e.target.value as RoleCode)}
            className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2"
          >
            <option value="branch_manager">Branch Manager</option>
            <option value="department_manager">Department Manager</option>
            <option value="admin">Admin</option>
            <option value="super_admin">Super Admin</option>
          </select>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setRuleModalOpen(false)}
              className="rounded-lg border border-[#E8ECE9] px-3 py-2"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-[#477A65] px-4 py-2 font-medium text-white"
            >
              Create Rule
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

