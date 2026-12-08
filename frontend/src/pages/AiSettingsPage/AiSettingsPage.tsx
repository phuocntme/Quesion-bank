import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Cpu,
  Edit2,
  Loader2,
  Plus,
  Sparkles,
  Trash2,
  Wifi,
  X,
} from "lucide-react";
import {
  useAiEmbedQuestions,
  useAiProviders,
  useAiStatus,
  useCreateAiProvider,
  useDeleteAiProvider,
  useTestAiProvider,
  useUpdateAiProvider,
} from "../../api/hooks";
import type { AiProviderKind, AiProviderOut } from "../../api/types";
import { AI_PROVIDER_LABELS } from "../../utils/labels";

const DEFAULT_MODELS: Record<AiProviderKind, string> = {
  gemini: "gemini-2.5-flash",
  openai: "gpt-4o-mini",
  anthropic: "claude-3-5-sonnet-latest",
  openai_compatible: "qwen2.5:14b",
};

export function AiSettingsPage() {
  const { data: status } = useAiStatus();
  const { data: providers = [], isLoading } = useAiProviders();
  const createProvider = useCreateAiProvider();
  const updateProvider = useUpdateAiProvider();
  const deleteProvider = useDeleteAiProvider();
  const testProvider = useTestAiProvider();
  const embedQuestions = useAiEmbedQuestions();

  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<AiProviderOut | null>(null);
  const [providerKind, setProviderKind] = useState<AiProviderKind>("gemini");
  const [displayName, setDisplayName] = useState("");
  const [modelName, setModelName] = useState("gemini-2.5-flash");
  const [embeddingModel, setEmbeddingModel] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [isDefault, setIsDefault] = useState(true);
  const [enabled, setEnabled] = useState(true);

  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  function openNew() {
    setEditing(null);
    setProviderKind("gemini");
    setDisplayName("Google Gemini BYOK");
    setModelName(DEFAULT_MODELS.gemini);
    setEmbeddingModel("text-embedding-004");
    setBaseUrl("");
    setApiKey("");
    setIsDefault(providers.length === 0);
    setEnabled(true);
    setErrorMsg(null);
    setShowForm(true);
  }

  function openEdit(p: AiProviderOut) {
    setEditing(p);
    setProviderKind((p.provider as AiProviderKind) || "gemini");
    setDisplayName(p.display_name);
    setModelName(p.model_name);
    setEmbeddingModel(p.embedding_model ?? "");
    setBaseUrl(p.base_url ?? "");
    setApiKey("");
    setIsDefault(p.is_default);
    setEnabled(p.enabled);
    setErrorMsg(null);
    setShowForm(true);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      if (editing) {
        await updateProvider.mutateAsync({
          id: editing.id,
          display_name: displayName.trim(),
          model_name: modelName.trim(),
          embedding_model: embeddingModel.trim() || null,
          base_url: baseUrl.trim() || null,
          ...(apiKey.trim() ? { api_key: apiKey.trim() } : {}),
          is_default: isDefault,
          enabled,
        });
        setStatusMsg("Đã cập nhật cấu hình AI.");
      } else {
        await createProvider.mutateAsync({
          provider: providerKind,
          display_name: displayName.trim() || AI_PROVIDER_LABELS[providerKind],
          model_name: modelName.trim(),
          embedding_model: embeddingModel.trim() || null,
          base_url: baseUrl.trim() || null,
          api_key: apiKey.trim() || null,
          is_default: isDefault,
          enabled,
        });
        setStatusMsg("Đã thêm cấu hình AI BYOK (API key được mã hóa Fernet khi lưu DB).");
      }
      setShowForm(false);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu cấu hình AI thất bại.");
    }
  }

  async function handleTest(id: string) {
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await testProvider.mutateAsync(id);
      if (res.ok) {
        setStatusMsg(`Kết nối ${res.provider} (${res.model_name}) thành công: ${res.message}`);
      } else {
        setErrorMsg(`Kiểm tra kết nối thất bại: ${res.message}`);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Kiểm tra kết nối AI thất bại.");
    }
  }

  async function handleEmbedAll() {
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await embedQuestions.mutateAsync({ limit: 100 });
      setStatusMsg(
        `Đã tạo embedding cho ${res.embedded_count} câu hỏi (bỏ qua ${res.skipped_count} câu chưa hỗ trợ/trống).`,
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Tạo embedding thất bại.");
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Cấu hình AI Đa nhà cung cấp (BYOK)</h2>
          <p className="text-sm text-slate-500">
            Hỗ trợ Gemini, OpenAI, Claude và Ollama cục bộ. Mọi tính năng lõi vẫn hoạt động đầy đủ khi tắt AI.
          </p>
        </div>

        <button
          type="button"
          onClick={openNew}
          className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          <Plus className="h-4 w-4" />
          Thêm Provider AI
        </button>
      </div>

      {/* Status Card */}
      <div
        className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border p-4 ${
          status?.enabled
            ? "border-emerald-200 bg-emerald-50/70 text-emerald-900"
            : "border-slate-200 bg-white text-slate-700"
        }`}
      >
        <div className="flex items-center gap-3">
          <Sparkles
            className={`h-5 w-5 ${status?.enabled ? "text-emerald-600" : "text-slate-400"}`}
          />
          <div className="text-sm">
            {status?.enabled && status.active_provider ? (
              <>
                <div className="font-semibold">
                  AI đang bật: {status.active_provider.display_name} (
                  {status.active_provider.model_name})
                </div>
                <div className="text-xs opacity-80">
                  Mọi câu hỏi do AI sinh ra luôn lưu ở trạng thái draft và đi qua QA Validator.
                </div>
              </>
            ) : (
              <>
                <div className="font-semibold">AI đang tắt (Chế độ ngoại tuyến thuần túy)</div>
                <div className="text-xs text-slate-500">
                  Thêm hoặc kích hoạt ít nhất 1 cấu hình BYOK nếu muốn dùng 5 luồng AI hỗ trợ.
                </div>
              </>
            )}
          </div>
        </div>

        <button
          type="button"
          disabled={!status?.enabled || embedQuestions.isPending}
          onClick={() => void handleEmbedAll()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          title={!status?.enabled ? "Cần bật 1 Provider AI để tạo vector embedding" : ""}
        >
          {embedQuestions.isPending ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Cpu className="h-3.5 w-3.5" />
          )}
          Tạo embedding tìm trùng ngữ nghĩa
        </button>
      </div>

      {statusMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{statusMsg}</span>
        </div>
      )}
      {errorMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {isLoading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Đang tải danh sách cấu hình AI...
        </div>
      ) : providers.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
          Chưa có cấu hình AI nào. Bấm <strong>Thêm Provider AI</strong> để kết nối Gemini, OpenAI, Claude hoặc Ollama.
        </div>
      ) : (
        <div className="space-y-3">
          {providers.map((p) => (
            <div
              key={p.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold text-slate-900">{p.display_name}</span>
                  <span className="rounded bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700">
                    {AI_PROVIDER_LABELS[p.provider] ?? p.provider}
                  </span>
                  {p.is_default && (
                    <span className="rounded bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-800">
                      Mặc định
                    </span>
                  )}
                  {!p.enabled && (
                    <span className="rounded bg-slate-200 px-2 py-0.5 text-xs text-slate-600">
                      Đang tắt
                    </span>
                  )}
                </div>
                <div className="font-mono text-xs text-slate-500">
                  Model: {p.model_name} • Key: {p.has_api_key ? p.api_key_masked : "(chưa đặt)"}
                  {p.base_url && ` • URL: ${p.base_url}`}
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() =>
                    updateProvider.mutate({ id: p.id, enabled: !p.enabled })
                  }
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  {p.enabled ? "Tắt" : "Bật"}
                </button>
                <button
                  type="button"
                  disabled={testProvider.isPending}
                  onClick={() => void handleTest(p.id)}
                  className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1.5 text-xs font-medium text-blue-700 hover:bg-blue-100"
                >
                  <Wifi className="h-3.5 w-3.5" />
                  Kiểm tra
                </button>
                <button
                  type="button"
                  onClick={() => openEdit(p)}
                  className="rounded-lg border border-slate-300 p-1.5 text-slate-600 hover:bg-slate-50"
                >
                  <Edit2 className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    if (window.confirm(`Xóa cấu hình "${p.display_name}"?`)) {
                      deleteProvider.mutate(p.id);
                    }
                  }}
                  className="rounded-lg border border-red-200 p-1.5 text-red-600 hover:bg-red-50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {showForm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-lg rounded-xl bg-white p-5 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 className="text-base font-bold text-slate-900">
                {editing ? "Cập nhật Provider AI" : "Thêm Provider AI (BYOK)"}
              </h3>
              <button
                type="button"
                onClick={() => setShowForm(false)}
                className="rounded p-1 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-3 text-sm">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Nhà cung cấp</label>
                <select
                  value={providerKind}
                  disabled={Boolean(editing)}
                  onChange={(e) => {
                    const kind = e.target.value as AiProviderKind;
                    setProviderKind(kind);
                    setModelName(DEFAULT_MODELS[kind]);
                    if (kind === "openai_compatible") {
                      setBaseUrl("http://127.0.0.1:11434/v1");
                    } else {
                      setBaseUrl("");
                    }
                  }}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 disabled:bg-slate-100"
                >
                  {Object.entries(AI_PROVIDER_LABELS).map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Tên hiển thị *</label>
                <input
                  type="text"
                  required
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2"
                />
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Model *</label>
                  <input
                    type="text"
                    required
                    value={modelName}
                    onChange={(e) => setModelName(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Embedding Model (tùy chọn)
                  </label>
                  <input
                    type="text"
                    value={embeddingModel}
                    onChange={(e) => setEmbeddingModel(e.target.value)}
                    placeholder="VD: text-embedding-3-small"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs"
                  />
                </div>
              </div>

              {providerKind === "openai_compatible" && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Base URL (Ollama / vLLM)
                  </label>
                  <input
                    type="text"
                    value={baseUrl}
                    onChange={(e) => setBaseUrl(e.target.value)}
                    placeholder="http://127.0.0.1:11434/v1"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs"
                  />
                </div>
              )}

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  API Key {editing ? "(để trống nếu giữ key cũ)" : ""}
                </label>
                <input
                  type="password"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder={editing?.api_key_masked || "Nhập API Key..."}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs"
                />
              </div>

              <div className="flex items-center gap-4 pt-1 text-xs">
                <label className="inline-flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={isDefault}
                    onChange={(e) => setIsDefault(e.target.checked)}
                  />
                  Đặt làm Provider mặc định
                </label>
                <label className="inline-flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={enabled}
                    onChange={(e) => setEnabled(e.target.checked)}
                  />
                  Đang kích hoạt
                </label>
              </div>

              <div className="flex justify-end gap-2 border-t border-slate-200 pt-3">
                <button
                  type="button"
                  onClick={() => setShowForm(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-slate-700 hover:bg-slate-50"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={createProvider.isPending || updateProvider.isPending}
                  className="rounded-lg bg-blue-600 px-4 py-2 font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  {editing ? "Cập nhật" : "Lưu Provider"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
