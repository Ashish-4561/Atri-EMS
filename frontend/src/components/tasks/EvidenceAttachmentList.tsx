import { useEffect, useState } from "react";
import { Download, Eye, FileText, Image as ImageIcon, Paperclip } from "lucide-react";
import { ApiError, apiClient } from "../../api/client";
import type { ActorRef } from "../../types/tasks";
import { Modal } from "../ui/Modal";

export interface EvidenceAttachmentItem {
  id: string;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  uploaded_by_user: ActorRef | null;
}

interface EvidenceAttachmentListProps {
  attachments: EvidenceAttachmentItem[];
  emptyText?: string;
  fetchBlob?: (attachmentId: string, download: boolean) => Promise<Blob>;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function EvidenceAttachmentList({
  attachments,
  emptyText = "No evidence attachments uploaded.",
  fetchBlob = (id, dl) => apiClient.fetchAttachmentBlob(id, dl),
}: EvidenceAttachmentListProps) {
  const [previewItem, setPreviewItem] = useState<EvidenceAttachmentItem | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [loadingId, setLoadingId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  function closePreview() {
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }
    setPreviewUrl(null);
    setPreviewItem(null);
  }

  async function handlePreview(item: EvidenceAttachmentItem) {
    setErrorMsg(null);
    setLoadingId(item.id);
    try {
      const blob = await fetchBlob(item.id, false);
      const url = URL.createObjectURL(blob);
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
      }
      setPreviewUrl(url);
      setPreviewItem(item);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Unable to load attachment preview.");
    } finally {
      setLoadingId(null);
    }
  }

  async function handleDownload(item: EvidenceAttachmentItem) {
    setErrorMsg(null);
    setLoadingId(item.id);
    try {
      const blob = await fetchBlob(item.id, true);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = item.original_filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Unable to download attachment.");
    } finally {
      setLoadingId(null);
    }
  }

  if (attachments.length === 0) {
    return <p className="text-xs text-[#858D88]">{emptyText}</p>;
  }

  return (
    <div className="space-y-2">
      {errorMsg && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs text-red-700">
          {errorMsg}
        </div>
      )}
      <ul className="divide-y divide-[#E8ECE9] rounded-lg border border-[#E8ECE9] bg-white">
        {attachments.map((att) => {
          const isPdf = att.content_type === "application/pdf";
          const isBusy = loadingId === att.id;
          return (
            <li
              key={att.id}
              className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs"
            >
              <div className="flex min-w-0 items-center gap-2">
                {isPdf ? (
                  <FileText className="h-4 w-4 shrink-0 text-[#C5A45B]" />
                ) : att.content_type.startsWith("image/") ? (
                  <ImageIcon className="h-4 w-4 shrink-0 text-[#477A65]" />
                ) : (
                  <Paperclip className="h-4 w-4 shrink-0 text-[#858D88]" />
                )}
                <div className="min-w-0">
                  <p className="truncate font-medium text-[#252B28]">{att.original_filename}</p>
                  <p className="text-[11px] text-[#858D88]">
                    {att.content_type} • {formatBytes(att.file_size_bytes)}
                    {att.uploaded_by_user ? ` • ${att.uploaded_by_user.full_name}` : ""}
                  </p>
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-1.5">
                <button
                  type="button"
                  disabled={isBusy}
                  onClick={() => void handlePreview(att)}
                  className="inline-flex items-center gap-1 rounded-md border border-[#E8ECE9] bg-[#F7F8F6] px-2.5 py-1 text-[11px] font-medium text-[#252B28] hover:bg-[#E8ECE9] disabled:opacity-50"
                >
                  <Eye className="h-3 w-3" />
                  Preview
                </button>
                <button
                  type="button"
                  disabled={isBusy}
                  onClick={() => void handleDownload(att)}
                  className="inline-flex items-center gap-1 rounded-md border border-[#477A65]/40 bg-white px-2.5 py-1 text-[11px] font-medium text-[#477A65] hover:bg-[#477A65]/5 disabled:opacity-50"
                >
                  <Download className="h-3 w-3" />
                  Download
                </button>
              </div>
            </li>
          );
        })}
      </ul>

      <Modal
        open={Boolean(previewItem && previewUrl)}
        onClose={closePreview}
        title={previewItem?.original_filename || "Evidence Preview"}
        subtitle={previewItem ? `${previewItem.content_type} • ${formatBytes(previewItem.file_size_bytes)}` : undefined}
        maxWidthClass="max-w-3xl"
      >
        {previewItem && previewUrl && (
          <div className="space-y-3">
            {previewItem.content_type === "application/pdf" ? (
              <iframe
                src={previewUrl}
                title={previewItem.original_filename}
                className="h-[70vh] w-full rounded-lg border border-[#E8ECE9]"
              />
            ) : (
              <div className="flex max-h-[70vh] items-center justify-center overflow-auto rounded-lg border border-[#E8ECE9] bg-[#F7F8F6] p-3">
                <img
                  src={previewUrl}
                  alt={previewItem.original_filename}
                  className="max-h-[64vh] max-w-full rounded object-contain"
                />
              </div>
            )}
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => void handleDownload(previewItem)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#477A65] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#3b6755]"
              >
                <Download className="h-3.5 w-3.5" />
                Download File
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
