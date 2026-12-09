import { useRef, useState } from "react";
import { ClipboardPaste, ImagePlus, Loader2 } from "lucide-react";
import { uploadAssetFile } from "../../api/hooks/assets";

export interface UploadedImageInfo {
  assetId: string;
  url: string;
  alt: string;
}

/** Extract the first image File from a React/DOM Clipboard DataTransfer object. */
export function extractClipboardImageFile(dataTransfer: DataTransfer | null): File | null {
  if (!dataTransfer) return null;
  const items = Array.from(dataTransfer.items ?? []);
  for (const item of items) {
    if (item.kind === "file" && item.type.startsWith("image/")) {
      const f = item.getAsFile();
      if (f) return f;
    }
  }
  const files = Array.from(dataTransfer.files ?? []);
  return files.find((f) => f.type.startsWith("image/")) ?? null;
}

interface ImageInsertToolbarProps {
  onUploaded: (info: UploadedImageInfo) => void;
  onError?: (message: string) => void;
  defaultAlt?: string;
  compact?: boolean;
  label?: string;
}

export function ImageInsertToolbar({
  onUploaded,
  onError,
  defaultAlt = "Hình minh họa",
  compact = false,
  label,
}: ImageInsertToolbarProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [uploading, setUploading] = useState(false);

  async function uploadSingleFile(file: File) {
    setUploading(true);
    try {
      const asset = await uploadAssetFile(file);
      const url = asset.url ?? (asset.file_path ? `/media/${asset.file_path}` : "");
      if (!url) {
        throw new Error("Máy chủ không trả về đường dẫn ảnh.");
      }
      const cleanName = file.name.replace(/\.[^.]+$/, "").trim();
      onUploaded({
        assetId: asset.id,
        url,
        alt: cleanName || defaultAlt,
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Không thể tải ảnh lên.";
      onError?.(msg);
    } finally {
      setUploading(false);
    }
  }

  async function handleClipboardButton() {
    if (!navigator.clipboard?.read) {
      onError?.("Hãy nhấn Ctrl+V trực tiếp trong khung để dán ảnh từ Clipboard.");
      return;
    }
    try {
      const clipItems = await navigator.clipboard.read();
      for (const item of clipItems) {
        const imgType = item.types.find((t) => t.startsWith("image/"));
        if (imgType) {
          const blob = await item.getType(imgType);
          const ext = imgType.split("/")[1] || "png";
          const file = new File([blob], `clipboard.${ext}`, { type: imgType });
          await uploadSingleFile(file);
          return;
        }
      }
      onError?.("Clipboard hiện chưa có ảnh. Hãy chụp ảnh màn hình hoặc copy ảnh rồi thử lại.");
    } catch {
      onError?.("Trình duyệt chưa cấp quyền đọc Clipboard tự động — hãy bấm vào khung soạn rồi nhấn Ctrl+V.");
    }
  }

  return (
    <div className="inline-flex flex-wrap items-center gap-1.5">
      {label && <span className="text-xs font-medium text-slate-600">{label}</span>}
      <input
        ref={inputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp,image/gif,image/svg+xml"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (file) void uploadSingleFile(file);
        }}
      />
      <button
        type="button"
        disabled={uploading}
        onClick={() => inputRef.current?.click()}
        className={`inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 ${
          compact ? "px-2 py-1 text-xs" : "px-2.5 py-1.5 text-xs"
        }`}
      >
        {uploading ? <Loader2 className="h-3.5 w-3.5 animate-spin text-blue-600" /> : <ImagePlus className="h-3.5 w-3.5 text-emerald-600" />}
        {uploading ? "Đang tải ảnh..." : "Tải ảnh từ máy"}
      </button>
      <button
        type="button"
        disabled={uploading}
        onClick={() => void handleClipboardButton()}
        title="Dán ảnh đã copy (hoặc bấm trực tiếp Ctrl+V)"
        className={`inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 font-medium text-blue-700 hover:bg-blue-100 disabled:opacity-50 ${
          compact ? "px-2 py-1 text-xs" : "px-2.5 py-1.5 text-xs"
        }`}
      >
        <ClipboardPaste className="h-3.5 w-3.5" />
        Dán ảnh (Ctrl+V)
      </button>
    </div>
  );
}
