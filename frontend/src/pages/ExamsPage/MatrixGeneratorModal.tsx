import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, Loader2, Plus, Sparkles, Trash2, X } from "lucide-react";
import { Link } from "react-router-dom";
import {
  useBlueprints,
  useBrandingProfiles,
  useGenerateExamFromMatrix,
  useTaxonomyTree,
} from "../../api/hooks";
import type {
  CognitiveLevel,
  ExamBlueprint,
  ExamGenerateOut,
  MatrixSlotIn,
  QuestionType,
} from "../../api/types";
import {
  COGNITIVE_LEVEL_LABELS,
  flattenTaxonomyTree,
  QUESTION_TYPE_LABELS,
} from "../../utils/labels";

interface MatrixGeneratorModalProps {
  open: boolean;
  onClose: () => void;
  onOpenExam: (examId: string) => void;
}

const ROMAN_PARTS = ["I", "II", "III", "IV", "V", "VI"];

function mapBlueprintToSlots(bp: ExamBlueprint): MatrixSlotIn[] {
  return bp.sections_json.map((s, idx) => {
    const count = Number(s.count ?? s.question_count ?? 4) || 4;
    return {
      part_label: String(s.part_label ?? s.part ?? ROMAN_PARTS[idx] ?? idx + 1),
      question_type: String(s.question_type ?? "mcq") as QuestionType,
      taxonomy_node_ids: [],
      cognitive_levels: [],
      tag_names: [],
      count,
      points_each: null,
    };
  });
}

export function MatrixGeneratorModal({
  open,
  onClose,
  onOpenExam,
}: MatrixGeneratorModalProps) {
  const { data: blueprints = [] } = useBlueprints();
  const { data: brandings = [] } = useBrandingProfiles();
  const { data: tree = [] } = useTaxonomyTree();
  const flatTax = useMemo(() => flattenTaxonomyTree(tree), [tree]);
  const generateExam = useGenerateExamFromMatrix();

  const [title, setTitle] = useState("Đề kiểm tra tự động theo ma trận");
  const [blueprintId, setBlueprintId] = useState("");
  const [brandingId, setBrandingId] = useState("");
  const [seed, setSeed] = useState("42");
  const [avoidDuplicates, setAvoidDuplicates] = useState(true);
  const [slots, setSlots] = useState<MatrixSlotIn[]>([
    {
      part_label: "I",
      question_type: "mcq",
      taxonomy_node_ids: [],
      cognitive_levels: [],
      tag_names: [],
      count: 12,
      points_each: null,
    },
    {
      part_label: "II",
      question_type: "true_false",
      taxonomy_node_ids: [],
      cognitive_levels: [],
      tag_names: [],
      count: 4,
      points_each: null,
    },
    {
      part_label: "III",
      question_type: "short_answer",
      taxonomy_node_ids: [],
      cognitive_levels: [],
      tag_names: [],
      count: 6,
      points_each: null,
    },
  ]);

  const [result, setResult] = useState<ExamGenerateOut | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const emptySelectedFolders = useMemo(() => {
    const map = new Map(flatTax.map((t) => [t.id, t]));
    const seen = new Set<string>();
    const empties: Array<{ id: string; name: string }> = [];
    for (const sl of slots) {
      const fid = sl.taxonomy_node_ids[0];
      if (!fid || seen.has(fid)) continue;
      const node = map.get(fid);
      if (node && node.total_question_count === 0) {
        seen.add(fid);
        empties.push({ id: fid, name: node.label });
      }
    }
    return empties;
  }, [slots, flatTax]);

  useEffect(() => {
    if (!open) return;
    setResult(null);
    setErrorMsg(null);
    if (!blueprintId && blueprints.length > 0) {
      const bp = blueprints[0];
      setBlueprintId(bp.id);
      if (bp.sections_json.length > 0) {
        setSlots(mapBlueprintToSlots(bp));
      }
    }
    if (!brandingId && brandings.length > 0) {
      setBrandingId(brandings.find((b) => b.is_default)?.id ?? brandings[0].id);
    }
  }, [open, blueprints, brandings, blueprintId, brandingId]);

  if (!open) return null;

  function handleSelectBlueprint(nextId: string) {
    setBlueprintId(nextId);
    const bp = blueprints.find((b) => b.id === nextId);
    if (bp && bp.sections_json.length > 0) {
      setSlots(mapBlueprintToSlots(bp));
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    setResult(null);
    if (!title.trim() || slots.length === 0) {
      setErrorMsg("Cần nhập tên đề và có ít nhất 1 dòng ma trận.");
      return;
    }

    const selectedBp = blueprints.find((b) => b.id === blueprintId);
    try {
      const res = await generateExam.mutateAsync({
        title: title.trim(),
        blueprint_id: blueprintId || null,
        blueprint_code: selectedBp?.code ?? null,
        branding_profile_id: brandingId || null,
        duration_minutes: selectedBp?.duration_minutes ?? null,
        total_points: selectedBp?.total_points ?? null,
        slots,
        avoid_duplicates: avoidDuplicates,
        seed: Number(seed) || 42,
      });
      if (res.deficits.length === 0) {
        onOpenExam(res.exam.id);
      } else {
        setResult(res);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Sinh đề theo ma trận thất bại.");
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
      <div className="flex max-h-[92vh] w-full max-w-4xl flex-col overflow-hidden rounded-xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-blue-600" />
            <h3 className="text-base font-bold text-slate-900">Sinh đề thi tự động theo Ma trận</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-slate-500 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 overflow-y-auto p-5">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-medium text-slate-700">Tên đề thi *</label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Seed ngẫu nhiên</label>
              <input
                type="number"
                value={seed}
                onChange={(e) => setSeed(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Khung đề (Blueprint)</label>
              <select
                value={blueprintId}
                onChange={(e) => handleSelectBlueprint(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Tùy chỉnh</option>
                {blueprints.map((bp) => (
                  <option key={bp.id} value={bp.id}>
                    {bp.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Thương hiệu</label>
              <select
                value={brandingId}
                onChange={(e) => setBrandingId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Mặc định</option>
                {brandings.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex items-end pb-2">
              <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={avoidDuplicates}
                  onChange={(e) => setAvoidDuplicates(e.target.checked)}
                />
                Tránh bốc câu gần giống nhau
              </label>
            </div>
          </div>

          <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-700">
                Các ô ma trận chọn câu ({slots.reduce((acc, s) => acc + s.count, 0)} câu)
              </span>
              <button
                type="button"
                onClick={() =>
                  setSlots((prev) => [
                    ...prev,
                    {
                      part_label: "I",
                      question_type: "mcq",
                      taxonomy_node_ids: [],
                      cognitive_levels: [],
                      tag_names: [],
                      count: 2,
                      points_each: null,
                    },
                  ])
                }
                className="inline-flex items-center gap-1 rounded border border-blue-200 bg-white px-2.5 py-1 text-xs font-medium text-blue-700"
              >
                <Plus className="h-3 w-3" />
                Thêm dòng ma trận
              </button>
            </div>

            {slots.map((slot, idx) => (
              <div key={idx} className="grid grid-cols-12 gap-2 rounded bg-white p-2 text-xs">
                <input
                  type="text"
                  value={slot.part_label}
                  onChange={(e) =>
                    setSlots((prev) =>
                      prev.map((s, i) => (i === idx ? { ...s, part_label: e.target.value } : s)),
                    )
                  }
                  placeholder="Phần"
                  className="col-span-1 rounded border border-slate-300 px-1.5 py-1 text-center font-semibold"
                />
                <select
                  value={slot.question_type}
                  onChange={(e) =>
                    setSlots((prev) =>
                      prev.map((s, i) =>
                        i === idx ? { ...s, question_type: e.target.value as QuestionType } : s,
                      ),
                    )
                  }
                  className="col-span-3 rounded border border-slate-300 px-1.5 py-1"
                >
                  {Object.entries(QUESTION_TYPE_LABELS).map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </select>
                <select
                  value={slot.taxonomy_node_ids[0] ?? ""}
                  onChange={(e) =>
                    setSlots((prev) =>
                      prev.map((s, i) =>
                        i === idx
                          ? { ...s, taxonomy_node_ids: e.target.value ? [e.target.value] : [] }
                          : s,
                      ),
                    )
                  }
                  className="col-span-3 rounded border border-slate-300 px-1.5 py-1"
                >
                  <option value="">Tất cả thư mục</option>
                  {flatTax.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.label} ({t.total_question_count})
                    </option>
                  ))}
                </select>
                <select
                  value={slot.cognitive_levels[0] ?? ""}
                  onChange={(e) =>
                    setSlots((prev) =>
                      prev.map((s, i) =>
                        i === idx
                          ? {
                              ...s,
                              cognitive_levels: e.target.value
                                ? [e.target.value as CognitiveLevel]
                                : [],
                            }
                          : s,
                      ),
                    )
                  }
                  className="col-span-2 rounded border border-slate-300 px-1.5 py-1"
                >
                  <option value="">Mọi mức độ</option>
                  {Object.entries(COGNITIVE_LEVEL_LABELS).map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </select>
                <input
                  type="number"
                  min={1}
                  max={100}
                  value={slot.count}
                  onChange={(e) =>
                    setSlots((prev) =>
                      prev.map((s, i) =>
                        i === idx ? { ...s, count: Number(e.target.value) || 1 } : s,
                      ),
                    )
                  }
                  className="col-span-1 rounded border border-slate-300 px-1.5 py-1"
                  title="Số câu"
                />
                <input
                  type="number"
                  step="0.05"
                  min={0}
                  value={slot.points_each ?? ""}
                  onChange={(e) =>
                    setSlots((prev) =>
                      prev.map((s, i) =>
                        i === idx
                          ? { ...s, points_each: e.target.value === "" ? null : Number(e.target.value) }
                          : s,
                      ),
                    )
                  }
                  placeholder="Tự nhập"
                  title="Để trống để tự nhập điểm từng câu sau khi tạo đề, hoặc nhập điểm mặc định cho nhóm câu này"
                  className="col-span-1 rounded border border-slate-300 px-1.5 py-1"
                />
                <button
                  type="button"
                  onClick={() => setSlots((prev) => prev.filter((_, i) => i !== idx))}
                  className="col-span-1 text-red-500 hover:bg-red-50"
                >
                  <Trash2 className="mx-auto h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>

          {emptySelectedFolders.length > 0 && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <span>
                Thư mục{" "}
                <strong>{emptySelectedFolders.map((f) => `"${f.name}"`).join(", ")}</strong> hiện
                có <strong>0 câu hỏi</strong> — hệ thống sẽ không bốc được câu từ thư mục này.
              </span>
            </div>
          )}

          {errorMsg && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              {errorMsg}
            </div>
          )}

          {result && (
            <div className="space-y-2 rounded-lg border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-950">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 font-bold">
                  <AlertTriangle className="h-4 w-4 text-amber-600" />
                  Đã tạo đề nháp nhưng kho câu hỏi còn thiếu {result.deficits.reduce((a, d) => a + d.missing, 0)} câu theo ma trận:
                </span>
                <button
                  type="button"
                  onClick={() => onOpenExam(result.exam.id)}
                  className="inline-flex items-center gap-1 rounded bg-emerald-600 px-3 py-1 font-semibold text-white hover:bg-emerald-700"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Mở đề vừa sinh
                </button>
              </div>
              <ul className="list-disc space-y-1 pl-5">
                {result.deficits.map((d, i) => (
                  <li key={i}>
                    Phần {d.part_label} ({QUESTION_TYPE_LABELS[d.question_type as QuestionType] ?? d.question_type}): yêu cầu{" "}
                    <strong>{d.requested}</strong>, chỉ tìm được <strong>{d.selected}</strong> (thiếu{" "}
                    <strong>{d.missing}</strong>) —{" "}
                    <Link to="/templates" className="font-semibold text-blue-700 hover:underline">
                      Sinh thêm từ Template SymPy
                    </Link>{" "}
                    hoặc{" "}
                    <Link to="/questions/new" className="font-semibold text-blue-700 hover:underline">
                      Soạn câu mới
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="flex justify-end gap-2 border-t border-slate-200 pt-3">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
            >
              Đóng
            </button>
            <button
              type="submit"
              disabled={generateExam.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {generateExam.isPending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Sparkles className="h-4 w-4" />
              )}
              {generateExam.isPending ? "Đang bốc câu theo ma trận..." : "Sinh đề tự động"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
