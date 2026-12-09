import { useState } from "react";
import {
  AlertCircle,
  ChevronDown,
  Copy,
  Edit2,
  Lock,
  Plus,
  Save,
  SlidersHorizontal,
  Trash2,
  X,
} from "lucide-react";
import { PageHeader } from "../../components/ui";
import {
  useBlueprints,
  useCreateBlueprint,
  useDeleteBlueprint,
  useUpdateBlueprint,
} from "../../api/hooks";
import type { ExamBlueprint, QuestionType } from "../../api/types";
import { QUESTION_TYPE_LABELS } from "../../utils/labels";
import {
  type BlueprintSectionDraft,
  cloneBlueprintAsDraft,
  computeDraftTotalPoints,
  normalizeBlueprintCode,
  parseSectionsDraft,
} from "./blueprintHelpers";

export function BlueprintsPage() {
  const { data: blueprints = [], isLoading } = useBlueprints();
  const createBp = useCreateBlueprint();
  const updateBp = useUpdateBlueprint();
  const deleteBp = useDeleteBlueprint();

  const [showModal, setShowModal] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [durationMinutes, setDurationMinutes] = useState("90");
  const [totalPoints, setTotalPoints] = useState("10");
  const [sections, setSections] = useState<BlueprintSectionDraft[]>([]);
  const [scoringJson, setScoringJson] = useState("{}");
  const [validationJson, setValidationJson] = useState("{}");
  const [showAdvancedJson, setShowAdvancedJson] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  function openNew() {
    setEditingId(null);
    setCode("custom_de_15p");
    setName("Đề kiểm tra tùy chỉnh");
    setDescription("");
    setDurationMinutes("45");
    const initSections: BlueprintSectionDraft[] = [
      { part_label: "I", title: "Trắc nghiệm khách quan", question_type: "mcq", count: 12, points_each: 0.25 },
      { part_label: "II", title: "Đúng / Sai", question_type: "true_false", count: 2, points_each: 1.0 },
      { part_label: "III", title: "Trả lời ngắn", question_type: "short_answer", count: 4, points_each: 0.5 },
      { part_label: "IV", title: "Tự luận", question_type: "essay", count: 1, points_each: 3.0 },
    ];
    setSections(initSections);
    setTotalPoints(String(computeDraftTotalPoints(initSections)));
    setScoringJson(
      JSON.stringify(
        { mcq: 0.25, true_false_progressive: [0.1, 0.25, 0.5, 1.0], short_answer: 0.5, essay: 3.0 },
        null,
        2,
      ),
    );
    setValidationJson(JSON.stringify({ max_short_answer_cells: 4, require_decimal_comma: true }, null, 2));
    setShowAdvancedJson(false);
    setErrorMsg(null);
    setShowModal(true);
  }

  function openClone(bp: ExamBlueprint) {
    const cloned = cloneBlueprintAsDraft(bp);
    setEditingId(null);
    setCode(cloned.code);
    setName(cloned.name);
    setDescription(cloned.description);
    setDurationMinutes(String(cloned.duration_minutes));
    setTotalPoints(String(cloned.total_points));
    setSections(cloned.sections);
    setScoringJson(cloned.scoringPolicyJson);
    setValidationJson(cloned.validationProfileJson);
    setShowAdvancedJson(false);
    setErrorMsg(null);
    setShowModal(true);
  }

  function openEdit(bp: ExamBlueprint) {
    setEditingId(bp.id);
    setCode(bp.code);
    setName(bp.name);
    setDescription(bp.description ?? "");
    setDurationMinutes(String(bp.duration_minutes));
    setTotalPoints(String(bp.total_points));
    setSections(parseSectionsDraft(bp.sections_json));
    setScoringJson(JSON.stringify(bp.scoring_policy_json ?? {}, null, 2));
    setValidationJson(JSON.stringify(bp.validation_profile_json ?? {}, null, 2));
    setShowAdvancedJson(false);
    setErrorMsg(null);
    setShowModal(true);
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);

    let parsedScoring: Record<string, unknown>;
    let parsedValidation: Record<string, unknown>;
    try {
      parsedScoring = JSON.parse(scoringJson || "{}") as Record<string, unknown>;
      parsedValidation = JSON.parse(validationJson || "{}") as Record<string, unknown>;
    } catch {
      setErrorMsg("Cú pháp JSON ở Chính sách điểm hoặc Hồ sơ kiểm định không hợp lệ.");
      return;
    }

    const sectionsPayload = sections.map((s, idx) => ({
      order_index: idx,
      part_label: s.part_label.trim() || String(idx + 1),
      title: s.title.trim() || `Phần ${s.part_label}`,
      question_type: s.question_type,
      count: Number(s.count) || 1,
      points_each: Number(s.points_each) || 0.25,
      target_points: Math.round((Number(s.count) || 1) * (Number(s.points_each) || 0.25) * 100) / 100,
    }));

    try {
      if (editingId) {
        await updateBp.mutateAsync({
          id: editingId,
          name: name.trim(),
          description: description.trim() || null,
          duration_minutes: Number(durationMinutes) || 90,
          total_points: Number(totalPoints) || 10,
          sections_json: sectionsPayload,
          scoring_policy_json: parsedScoring,
          validation_profile_json: parsedValidation,
        });
        setStatusMsg("Đã cập nhật khung ma trận đề thi.");
      } else {
        await createBp.mutateAsync({
          code: normalizeBlueprintCode(code),
          name: name.trim(),
          description: description.trim() || null,
          duration_minutes: Number(durationMinutes) || 90,
          total_points: Number(totalPoints) || 10,
          sections_json: sectionsPayload,
          scoring_policy_json: parsedScoring,
          validation_profile_json: parsedValidation,
        });
        setStatusMsg("Đã tạo khung ma trận đề thi mới.");
      }
      setShowModal(false);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu khung ma trận thất bại.");
    }
  }

  async function handleDelete(bp: ExamBlueprint) {
    if (!window.confirm(`Xóa khung đề "${bp.name}"?`)) return;
    setErrorMsg(null);
    try {
      await deleteBp.mutateAsync(bp.id);
      setStatusMsg(`Đã xóa khung đề "${bp.name}".`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Không thể xóa khung đề.");
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <PageHeader
        icon={<SlidersHorizontal className="h-5 w-5" />}
        title="Khung đề & Ma trận (Blueprints)"
        description="Cấu trúc chuẩn Công văn 7991 hoặc tùy chỉnh số lượng câu, điểm từng phần cho bài kiểm tra 15p / 45p / Học kỳ."
        actions={
          <button
            type="button"
            onClick={openNew}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            Tạo khung đề mới
          </button>
        }
      />

      {statusMsg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
          {statusMsg}
        </div>
      )}
      {errorMsg && !showModal && (
        <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {isLoading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Đang tải danh sách khung đề...
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {blueprints.map((bp) => (
            <div
              key={bp.id}
              className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-bold text-slate-900">{bp.name}</h3>
                      {bp.is_system ? (
                        <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                          <Lock className="h-3 w-3" />
                          Chuẩn hệ thống
                        </span>
                      ) : (
                        <span className="rounded bg-blue-50 px-2 py-0.5 text-[11px] font-semibold text-blue-700">
                          Tùy chỉnh
                        </span>
                      )}
                    </div>
                    <div className="mt-0.5 font-mono text-xs text-slate-500">
                      Mã: {bp.code} • {bp.duration_minutes} phút • {bp.total_points} điểm
                    </div>
                  </div>
                </div>

                {bp.description && <p className="text-xs text-slate-600">{bp.description}</p>}

                <div className="space-y-1 rounded-lg bg-slate-50 p-2.5 text-xs">
                  {bp.sections_json.map((sec, idx) => (
                    <div key={idx} className="flex items-center justify-between gap-2">
                      <span className="font-medium text-slate-700">
                        Phần {String(sec.part_label ?? idx + 1)}: {String(sec.title ?? "")}
                      </span>
                      <span className="text-slate-500">
                        {QUESTION_TYPE_LABELS[sec.question_type as QuestionType] ??
                          String(sec.question_type)}{" "}
                        • {String(sec.count ?? sec.question_count ?? "-")} câu
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="mt-4 flex flex-wrap justify-end gap-2 border-t border-slate-100 pt-3">
                <button
                  type="button"
                  onClick={() => openClone(bp)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Copy className="h-3.5 w-3.5" />
                  Nhân bản
                </button>
                {!bp.is_system && (
                  <>
                    <button
                      type="button"
                      onClick={() => openEdit(bp)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Edit2 className="h-3.5 w-3.5" />
                      Sửa
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDelete(bp)}
                      className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-3 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Xóa
                    </button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="flex max-h-[92vh] w-full max-w-3xl flex-col overflow-hidden rounded-xl bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
              <h3 className="text-base font-bold text-slate-900">
                {editingId ? "Chỉnh sửa khung đề" : "Tạo khung đề tùy chỉnh"}
              </h3>
              <button
                type="button"
                onClick={() => setShowModal(false)}
                className="rounded p-1 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSave} className="space-y-4 overflow-y-auto p-5">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Mã định danh (chỉ chữ thường, số, _)
                  </label>
                  <input
                    type="text"
                    required
                    disabled={Boolean(editingId)}
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm disabled:bg-slate-100"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Tên khung đề *</label>
                  <input
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Thời gian (phút)</label>
                  <input
                    type="number"
                    min={5}
                    max={600}
                    value={durationMinutes}
                    onChange={(e) => setDurationMinutes(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Tổng điểm</label>
                  <input
                    type="number"
                    step="0.25"
                    min={0.5}
                    value={totalPoints}
                    onChange={(e) => setTotalPoints(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Mô tả</label>
                <input
                  type="text"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-700">Cấu trúc các phần</span>
                  <button
                    type="button"
                    onClick={() => {
                      const next = [
                        ...sections,
                        {
                          part_label: String(sections.length + 1),
                          title: `Phần ${sections.length + 1}`,
                          question_type: "mcq",
                          count: 4,
                          points_each: 0.25,
                        },
                      ];
                      setSections(next);
                      setTotalPoints(String(computeDraftTotalPoints(next)));
                    }}
                    className="rounded border border-blue-300 bg-white px-2 py-1 text-xs font-medium text-blue-700 hover:bg-blue-50"
                  >
                    + Thêm phần
                  </button>
                </div>

                {sections.map((sec, idx) => (
                  <div key={idx} className="grid grid-cols-12 gap-2 rounded bg-white p-2 text-xs">
                    <input
                      type="text"
                      value={sec.part_label}
                      onChange={(e) =>
                        setSections((prev) =>
                          prev.map((s, i) => (i === idx ? { ...s, part_label: e.target.value } : s)),
                        )
                      }
                      placeholder="Phần"
                      className="col-span-2 rounded border border-slate-300 px-2 py-1"
                    />
                    <input
                      type="text"
                      value={sec.title}
                      onChange={(e) =>
                        setSections((prev) =>
                          prev.map((s, i) => (i === idx ? { ...s, title: e.target.value } : s)),
                        )
                      }
                      placeholder="Tiêu đề phần"
                      className="col-span-4 rounded border border-slate-300 px-2 py-1"
                    />
                    <select
                      value={sec.question_type}
                      onChange={(e) =>
                        setSections((prev) =>
                          prev.map((s, i) =>
                            i === idx ? { ...s, question_type: e.target.value } : s,
                          ),
                        )
                      }
                      className="col-span-2 rounded border border-slate-300 px-1.5 py-1"
                    >
                      {Object.entries(QUESTION_TYPE_LABELS).map(([k, label]) => (
                        <option key={k} value={k}>
                          {label}
                        </option>
                      ))}
                    </select>
                    <input
                      type="number"
                      min={1}
                      value={sec.count}
                      onChange={(e) => {
                        const next = sections.map((s, i) =>
                          i === idx ? { ...s, count: Number(e.target.value) || 1 } : s,
                        );
                        setSections(next);
                        setTotalPoints(String(computeDraftTotalPoints(next)));
                      }}
                      className="col-span-1 rounded border border-slate-300 px-1.5 py-1"
                      title="Số câu"
                    />
                    <input
                      type="number"
                      step="0.05"
                      min={0.05}
                      value={sec.points_each}
                      onChange={(e) => {
                        const next = sections.map((s, i) =>
                          i === idx ? { ...s, points_each: Number(e.target.value) || 0.25 } : s,
                        );
                        setSections(next);
                        setTotalPoints(String(computeDraftTotalPoints(next)));
                      }}
                      className="col-span-2 rounded border border-slate-300 px-1.5 py-1"
                      title="Điểm/câu"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        const next = sections.filter((_, i) => i !== idx);
                        setSections(next);
                        setTotalPoints(String(computeDraftTotalPoints(next)));
                      }}
                      className="col-span-1 rounded text-red-500 hover:bg-red-50"
                      title="Xóa phần"
                    >
                      <Trash2 className="mx-auto h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50/70">
                <button
                  type="button"
                  aria-expanded={showAdvancedJson}
                  onClick={() => setShowAdvancedJson((v) => !v)}
                  className="flex w-full items-center justify-between px-3.5 py-2.5 text-left text-xs font-semibold text-slate-700 hover:bg-slate-100/70"
                >
                  <span>
                    Tùy chỉnh nâng cao (JSON — mặc định đã cấu hình chuẩn, không cần sửa)
                  </span>
                  <ChevronDown
                    className={`h-4 w-4 text-slate-500 transition-transform ${
                      showAdvancedJson ? "rotate-180" : ""
                    }`}
                  />
                </button>

                {showAdvancedJson && (
                  <div className="grid grid-cols-1 gap-3 border-t border-slate-200 bg-white p-3 sm:grid-cols-2">
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">
                        Chính sách điểm (scoring_policy_json)
                      </label>
                      <textarea
                        rows={5}
                        value={scoringJson}
                        onChange={(e) => setScoringJson(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">
                        Hồ sơ kiểm định (validation_profile_json)
                      </label>
                      <textarea
                        rows={5}
                        value={validationJson}
                        onChange={(e) => setValidationJson(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
                      />
                    </div>
                  </div>
                )}
              </div>

              {errorMsg && (
                <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {errorMsg}
                </div>
              )}

              <div className="flex justify-end gap-2 border-t border-slate-200 pt-3">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={createBp.isPending || updateBp.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  <Save className="h-4 w-4" />
                  {editingId ? "Cập nhật khung đề" : "Tạo khung đề"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
