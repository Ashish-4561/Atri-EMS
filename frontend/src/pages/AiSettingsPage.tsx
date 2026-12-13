import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Cpu, RefreshCw, Shield, XCircle } from "lucide-react";
import { apiClient } from "../api/client";
import type { AiAdminStatusOut } from "../types/ai";

export function AiSettingsPage() {
  const [statusData, setStatusData] = useState<AiAdminStatusOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [testing, setTesting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function loadStatus(isTest = false) {
    setErrorMessage(null);
    if (isTest) {
      setTesting(true);
    } else {
      setLoading(true);
    }
    try {
      const data = isTest
        ? await apiClient.testAiConnection()
        : await apiClient.getAiAdminStatus();
      setStatusData(data);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to inspect Ollama configuration."
      );
    } finally {
      setLoading(false);
      setTesting(false);
    }
  }

  useEffect(() => {
    void loadStatus(false);
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#252B28]">AI & Local Ollama Configuration</h2>
          <p className="mt-1 text-sm text-[#858D88]">
            Verify local Ollama runtime connectivity, configured model availability, and read-only safety controls.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadStatus(true)}
          disabled={testing || loading}
          className="inline-flex items-center gap-2 rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755] disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${testing ? "animate-spin" : ""}`} />
          {testing ? "Testing Connection..." : "Test Ollama Connection"}
        </button>
      </div>

      {errorMessage && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-[#C0564B]/40 bg-[#C0564B]/10 p-4 text-sm text-[#8c362d]"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <p>{errorMessage}</p>
        </div>
      )}

      {loading ? (
        <div className="rounded-xl border border-[#E8ECE9] bg-white p-6 text-sm text-[#858D88]">
          Checking Ollama runtime configuration...
        </div>
      ) : (
        statusData && (
          <>
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
              <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
                <p className="text-xs font-medium tracking-wide text-[#858D88] uppercase">
                  AI Feature Flag
                </p>
                <div className="mt-3 flex items-center gap-2">
                  {statusData.ai_enabled ? (
                    <CheckCircle2 className="h-5 w-5 text-[#477A65]" />
                  ) : (
                    <XCircle className="h-5 w-5 text-[#C0564B]" />
                  )}
                  <span className="text-base font-semibold text-[#252B28]">
                    {statusData.ai_enabled ? "Enabled" : "Disabled"}
                  </span>
                </div>
              </div>

              <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
                <p className="text-xs font-medium tracking-wide text-[#858D88] uppercase">
                  Ollama Runtime
                </p>
                <div className="mt-3 flex items-center gap-2">
                  {statusData.ollama_reachable ? (
                    <CheckCircle2 className="h-5 w-5 text-[#477A65]" />
                  ) : (
                    <XCircle className="h-5 w-5 text-[#C0564B]" />
                  )}
                  <span className="text-base font-semibold text-[#252B28]">
                    {statusData.ollama_reachable ? "Online" : "Offline"}
                  </span>
                </div>
              </div>

              <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
                <p className="text-xs font-medium tracking-wide text-[#858D88] uppercase">
                  Configured Model
                </p>
                <div className="mt-3 flex items-center gap-2">
                  <Cpu className="h-5 w-5 text-[#C5A45B]" />
                  <span className="text-base font-semibold text-[#252B28]">
                    {statusData.configured_model}
                  </span>
                </div>
              </div>

              <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
                <p className="text-xs font-medium tracking-wide text-[#858D88] uppercase">
                  Model Availability
                </p>
                <div className="mt-3 flex items-center gap-2">
                  {statusData.model_available ? (
                    <CheckCircle2 className="h-5 w-5 text-[#477A65]" />
                  ) : (
                    <AlertTriangle className="h-5 w-5 text-[#C5A45B]" />
                  )}
                  <span className="text-base font-semibold text-[#252B28]">
                    {statusData.model_available ? "Ready" : "Not Available"}
                  </span>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-[#E8ECE9] bg-white p-6 shadow-xs">
              <h3 className="text-sm font-semibold text-[#252B28]">Connection & Diagnostics</h3>
              <p className="mt-2 rounded-lg border border-[#E8ECE9] bg-[#F7F8F6] px-4 py-3 text-sm text-[#252B28]">
                {statusData.status_message}
              </p>

              <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-3">
                <div>
                  <dt className="text-xs font-medium text-[#858D88]">Ollama Base URL (env)</dt>
                  <dd className="mt-1 font-mono text-xs text-[#252B28]">
                    {statusData.ollama_base_url}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-[#858D88]">Request Timeout</dt>
                  <dd className="mt-1 font-mono text-xs text-[#252B28]">
                    {statusData.timeout_seconds}s
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-[#858D88]">Last Checked</dt>
                  <dd className="mt-1 text-xs text-[#252B28]">
                    {new Date(statusData.checked_at).toLocaleString()}
                  </dd>
                </div>
              </dl>

              <div className="mt-5 border-t border-[#E8ECE9] pt-4">
                <p className="text-xs font-semibold tracking-wide text-[#858D88] uppercase">
                  Installed Local Ollama Models
                </p>
                {statusData.installed_models.length === 0 ? (
                  <p className="mt-2 text-xs text-[#858D88]">
                    No installed models reported (ensure Ollama is running and pull{" "}
                    <code className="rounded bg-[#F7F8F6] px-1 py-0.5">
                      ollama pull {statusData.configured_model}
                    </code>
                    ).
                  </p>
                ) : (
                  <div className="mt-2 flex flex-wrap gap-2">
                    {statusData.installed_models.map((name) => (
                      <span
                        key={name}
                        className="rounded-full border border-[#E8ECE9] bg-[#F7F8F6] px-3 py-1 font-mono text-xs text-[#252B28]"
                      >
                        {name}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="rounded-xl border border-[#E8ECE9] bg-white p-6 shadow-xs">
              <div className="flex items-center gap-2">
                <Shield className="h-4 w-4 text-[#477A65]" />
                <h3 className="text-sm font-semibold text-[#252B28]">
                  Environment Configuration & Security Policy
                </h3>
              </div>
              <p className="mt-2 text-xs text-[#858D88]">
                Local AI settings are controlled exclusively via backend environment variables (
                <code>AI_ENABLED</code>, <code>OLLAMA_BASE_URL</code>, <code>OLLAMA_MODEL</code>,{" "}
                <code>OLLAMA_TIMEOUT_SECONDS</code>) with no paid cloud AI integrations. All queries
                are strictly read-only, scoped by user RBAC, and exclude credentials and raw SQL.
              </p>
            </div>
          </>
        )
      )}
    </div>
  );
}
