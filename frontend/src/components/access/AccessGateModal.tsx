import { useEffect, useState } from "react";
import { KeyRound, Lock } from "lucide-react";
import { UNAUTHORIZED_EVENT } from "../../api/client";
import { useAccessStatus, useVerifyAccessKey } from "../../api/hooks";

export function AccessGateModal() {
  const { data: status, refetch } = useAccessStatus();
  const verify = useVerifyAccessKey();
  const [keyInput, setKeyInput] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [forcedOpen, setForcedOpen] = useState(false);

  useEffect(() => {
    const handler = () => {
      setForcedOpen(true);
      void refetch();
    };
    window.addEventListener(UNAUTHORIZED_EVENT, handler);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, handler);
  }, [refetch]);

  const shouldShow = Boolean(status?.auth_required && !status.authenticated) || forcedOpen;
  if (!shouldShow) return null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    try {
      await verify.mutateAsync(keyInput);
      setForcedOpen(false);
      setKeyInput("");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Mã truy cập không hợp lệ.");
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="access-gate-title"
    >
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl"
      >
        <div className="mb-4 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
            <Lock className="h-5 w-5" />
          </div>
          <div>
            <h2 id="access-gate-title" className="text-lg font-semibold text-slate-900">
              Xác thực quyền truy cập
            </h2>
            <p className="text-xs text-slate-500">
              Nhập APP_ACCESS_KEY để mở khóa kho câu hỏi và tài nguyên ảnh.
            </p>
          </div>
        </div>

        <label className="mb-2 block text-sm font-medium text-slate-700" htmlFor="access-key-input">
          Mã truy cập (Access Key)
        </label>
        <div className="relative mb-3">
          <KeyRound className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
          <input
            id="access-key-input"
            type="password"
            value={keyInput}
            onChange={(e) => setKeyInput(e.target.value)}
            placeholder="Nhập mã truy cập..."
            required
            autoFocus
            className="w-full rounded-lg border border-slate-300 py-2 pr-3 pl-9 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-200 focus:outline-none"
          />
        </div>

        {errorMsg && (
          <p className="mb-3 rounded-md bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
            {errorMsg}
          </p>
        )}

        <button
          type="submit"
          disabled={verify.isPending || !keyInput.trim()}
          className="w-full rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {verify.isPending ? "Đang xác thực..." : "Mở khóa hệ thống"}
        </button>
      </form>
    </div>
  );
}
