import { useEffect, useMemo, useState } from "react";
import { AlertCircle, AlertTriangle, Copy, FileDown, Plus, Save, Shuffle, Trash2 } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import {
  useBlueprints,
  useBrandingProfiles,
  useExam,
  useExamDuplicates,
  useSwapExamItem,
  useTaxonomyTree,
  useUpdateExam,
  useUpdateExamStructure,
} from "../../api/hooks";
import type { ExamItem, ExamSection, ExamVariantOut, ExportJob, Question, QuestionType } from "../../api/types";
import { ExportModal } from "../../components/export/ExportModal";
import {
  EXAM_STATUS_LABELS,
  flattenTaxonomyTree,
  QUESTION_TYPE_LABELS,
} from "../../utils/labels";
import { ExamSectionItemRow } from "./ExamSectionItemRow";
import { ExamVariantsPanel } from "./ExamVariantsPanel";
import { QuestionPickerModal } from "./QuestionPickerModal";

const PART_ROMAN = ["I", "II", "III", "IV", "V", "VI"];

function serializeSectionsForCompare(secs: ExamSection[]): string {
  return JSON.stringify(
    secs.map((sec, sIdx) => ({
      order_index: sIdx,
      part_label: sec.part_label,
      title: sec.title,
      instructions: sec.instructions ?? "",
      question_type: sec.question_type,
      target_points: sec.target_points ?? null,
      items: (sec.items ?? []).map((it, iIdx) => ({
        question_id: it.question_id,
        order_index: iIdx,
        points_override: it.points_override ?? null,
        lock_position: Boolean(it.lock_position),
        lock_inner_shuffle: Boolean(it.lock_inner_shuffle),
      })),
    })),
  );
}

export function ExamDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: exam, isLoading, isError, error } = useExam(id);
  const { data: blueprints = [] } = useBlueprints();
  const { data: brandings = [] } = useBrandingProfiles();
  const { data: tree = [] } = useTaxonomyTree();
  const flatTax = useMemo(() => flattenTaxonomyTree(tree), [tree]);

  const updateExam = useUpdateExam();
  const updateStructure = useUpdateExamStructure();
  const swapItem = useSwapExamItem();
  const [dupCheckEnabled, setDupCheckEnabled] = useState(false);
  const { data: examDuplicates, refetch: refetchExamDups, isFetching: checkingDups } =
    useExamDuplicates(id, dupCheckEnabled);

  const [activeTab, setActiveTab] = useState<"structure" | "variants">("structure");
  const [swappingItemId, setSwappingItemId] = useState<string | null>(null);
  const [exportModalState, setExportModalState] = useState<{
    open: boolean;
    targetType: ExportJob["target_type"];
    targetId: string;
    targetTitle: string;
    defaultFormat?: ExportJob["format"];
  }>({
    open: false,
    targetType: "exam",
    targetId: "",
    targetTitle: "",
  });

  const [title, setTitle] = useState("");
  const [code, setCode] = useState("");
  const [schoolYear, setSchoolYear] = useState("");
  const [subjectLabel, setSubjectLabel] = useState("Toán");
  const [gradeLabel, setGradeLabel] = useState("");
  const [durationMinutes, setDurationMinutes] = useState("90");
  const [totalPoints, setTotalPoints] = useState("10");
  const [status, setStatus] = useState("draft");
  const [blueprintId, setBlueprintId] = useState("");
  const [brandingId, setBrandingId] = useState("");
  const [notes, setNotes] = useState("");
  const [sections, setSections] = useState<ExamSection[]>([]);

  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [pickerSectionIdx, setPickerSectionIdx] = useState<number | null>(null);
  const [sectionQuickPts, setSectionQuickPts] = useState<Record<number, string>>({});

  useEffect(() => {
    if (!exam) return;
    setTitle(exam.title);
    setCode(exam.code ?? "");
    setSchoolYear(exam.school_year ?? "");
    setSubjectLabel(exam.subject_label ?? "Toán");
    setGradeLabel(exam.grade_label ?? "");
    setDurationMinutes(String(exam.duration_minutes));
    setTotalPoints(String(exam.total_points));
    setStatus(exam.status);
    setBlueprintId(exam.blueprint_id ?? "");
    setBrandingId(exam.branding_profile_id ?? "");
    setNotes(exam.notes ?? "");
    setSections(
      (exam.sections ?? []).map((sec) => ({
        ...sec,
        items: [...(sec.items ?? [])].sort((a, b) => a.order_index - b.order_index),
      })),
    );
  }, [exam]);

  const savedQuestionCount = useMemo(
    () => (exam?.sections ?? []).reduce((sum, s) => sum + (s.items?.length ?? 0), 0),
    [exam],
  );
  const draftQuestionCount = useMemo(
    () => sections.reduce((sum, s) => sum + (s.items?.length ?? 0), 0),
    [sections],
  );
  const hasUnsavedStructure = useMemo(() => {
    if (!exam) return false;
    const savedNorm: ExamSection[] = (exam.sections ?? []).map((sec) => ({
      ...sec,
      items: [...(sec.items ?? [])].sort((a, b) => a.order_index - b.order_index),
    }));
    return serializeSectionsForCompare(sections) !== serializeSectionsForCompare(savedNorm);
  }, [exam, sections]);

  const totalAssignedPoints = useMemo(() => {
    const sum = sections.reduce(
      (acc, sec) =>
        acc +
        (sec.items ?? []).reduce(
          (s, it) => s + (typeof it.points_override === "number" ? it.points_override : 0),
          0,
        ),
      0,
    );
    return Math.round(sum * 100) / 100;
  }, [sections]);

  const missingPointsCount = useMemo(
    () =>
      sections.reduce(
        (acc, sec) => acc + (sec.items ?? []).filter((it) => it.points_override == null).length,
        0,
      ),
    [sections],
  );

  if (isLoading) {
    return (
      <div className="mx-auto max-w-6xl rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Đang tải thông tin đề thi...
      </div>
    );
  }

  if (isError || !exam) {
    return (
      <div className="mx-auto max-w-3xl space-y-3 rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
        <p>{error instanceof Error ? error.message : "Không tìm thấy đề thi."}</p>
        <Link to="/exams" className="inline-block font-medium text-blue-700 hover:underline">
          ← Quay lại Danh sách đề thi
        </Link>
      </div>
    );
  }

  async function handleSaveMeta(e: React.FormEvent) {
    e.preventDefault();
    if (!exam) return;
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      await updateExam.mutateAsync({
        id: exam.id,
        title: title.trim() || exam.title,
        code: code.trim() || null,
        school_year: schoolYear.trim() || null,
        subject_label: subjectLabel.trim() || "Toán",
        grade_label: gradeLabel.trim() || null,
        duration_minutes: Number(durationMinutes) || 90,
        total_points: Number(totalPoints) || 10,
        status,
        blueprint_id: blueprintId || null,
        branding_profile_id: brandingId || null,
        notes: notes.trim() || null,
      });
      setStatusMsg("Đã lưu thông tin đề thi.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu thông tin đề thi thất bại.");
    }
  }

  async function handleSaveStructure(): Promise<boolean> {
    if (!exam) return false;
    setStatusMsg(null);
    setErrorMsg(null);
    const normalized: ExamSection[] = sections.map((sec, sIdx) => ({
      ...sec,
      order_index: sIdx,
      items: (sec.items ?? []).map((it, iIdx) => ({
        question_id: it.question_id,
        order_index: iIdx,
        points_override: it.points_override ?? null,
        lock_position: Boolean(it.lock_position),
        lock_inner_shuffle: Boolean(it.lock_inner_shuffle),
      })),
    }));
    try {
      await updateStructure.mutateAsync({ id: exam.id, sections: normalized });
      setStatusMsg("Đã lưu cấu trúc phần & danh sách câu hỏi của đề thi.");
      return true;
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu cấu trúc đề thi thất bại.");
      return false;
    }
  }

  async function handleSwitchToVariants() {
    if (hasUnsavedStructure) {
      const ok = await handleSaveStructure();
      if (!ok) return;
    }
    setActiveTab("variants");
  }

  async function handleOpenExamExport() {
    if (!exam) return;
    if (draftQuestionCount === 0) {
      setErrorMsg(
        "Đề thi chưa có câu hỏi nào. Hãy bấm 'Chọn câu hỏi từ kho' ở các phần bên dưới trước khi xuất tệp.",
      );
      return;
    }
    if (hasUnsavedStructure) {
      const ok = await handleSaveStructure();
      if (!ok) return;
    }
    setExportModalState({
      open: true,
      targetType: "exam",
      targetId: exam.id,
      targetTitle: exam.title,
    });
  }

  function addSection() {
    const nextIdx = sections.length;
    const partLabel = PART_ROMAN[nextIdx] ?? String(nextIdx + 1);
    setSections((prev) => [
      ...prev,
      {
        order_index: nextIdx,
        part_label: partLabel,
        title: `Phần ${partLabel}`,
        instructions: "",
        question_type: "mcq",
        target_points: null,
        items: [],
      },
    ]);
  }

  function updateSection(idx: number, patch: Partial<ExamSection>) {
    setSections((prev) => prev.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
  }

  function removeSection(idx: number) {
    const sec = sections[idx];
    if (
      (sec.items?.length ?? 0) > 0 &&
      !window.confirm(`Phần "${sec.title}" đang có ${sec.items?.length} câu hỏi. Xác nhận xóa phần này?`)
    ) {
      return;
    }
    setSections((prev) => prev.filter((_, i) => i !== idx));
  }

  function addQuestionToSection(q: Question) {
    if (pickerSectionIdx === null) return;
    setSections((prev) =>
      prev.map((sec, sIdx) => {
        if (sIdx !== pickerSectionIdx) return sec;
        const current = sec.items ?? [];
        if (current.some((it) => it.question_id === q.id)) return sec;
        const nextItems: ExamItem[] = [
          ...current,
          {
            question_id: q.id,
            order_index: current.length,
            points_override: null,
            lock_position: false,
            lock_inner_shuffle: false,
          },
        ];
        return { ...sec, items: nextItems };
      }),
    );
  }

  function moveSectionItem(secIdx: number, itemIdx: number, delta: -1 | 1) {
    setSections((prev) =>
      prev.map((sec, sIdx) => {
        if (sIdx !== secIdx) return sec;
        const list = [...(sec.items ?? [])];
        const target = itemIdx + delta;
        if (target < 0 || target >= list.length) return sec;
        const [moved] = list.splice(itemIdx, 1);
        list.splice(target, 0, moved);
        return { ...sec, items: list };
      }),
    );
  }

  function updateSectionItem(secIdx: number, itemIdx: number, patch: Partial<ExamItem>) {
    setSections((prev) =>
      prev.map((sec, sIdx) => {
        if (sIdx !== secIdx) return sec;
        return {
          ...sec,
          items: (sec.items ?? []).map((it, iIdx) => (iIdx === itemIdx ? { ...it, ...patch } : it)),
        };
      }),
    );
  }

  function removeSectionItem(secIdx: number, itemIdx: number) {
    setSections((prev) =>
      prev.map((sec, sIdx) => {
        if (sIdx !== secIdx) return sec;
        return {
          ...sec,
          items: (sec.items ?? []).filter((_, iIdx) => iIdx !== itemIdx),
        };
      }),
    );
  }

  function applyUniformPointsToSection(secIdx: number, ptsPerQuestion: number) {
    if (!Number.isFinite(ptsPerQuestion) || ptsPerQuestion < 0) return;
    setSections((prev) =>
      prev.map((sec, sIdx) => {
        if (sIdx !== secIdx) return sec;
        const nextItems = (sec.items ?? []).map((it) => ({
          ...it,
          points_override: ptsPerQuestion,
        }));
        const sum = Math.round(ptsPerQuestion * nextItems.length * 100) / 100;
        return {
          ...sec,
          target_points: nextItems.length > 0 ? sum : sec.target_points,
          items: nextItems,
        };
      }),
    );
  }

  function splitTargetPointsAcrossSection(secIdx: number) {
    const sec = sections[secIdx];
    const count = sec?.items?.length ?? 0;
    const target = sec?.target_points;
    if (!sec || count === 0 || target == null || target <= 0) return;
    const each = Math.round((target / count) * 10000) / 10000;
    setSections((prev) =>
      prev.map((s, sIdx) =>
        sIdx === secIdx
          ? { ...s, items: (s.items ?? []).map((it) => ({ ...it, points_override: each })) }
          : s,
      ),
    );
  }

  const activePickerIds = new Set(
    pickerSectionIdx !== null
      ? (sections[pickerSectionIdx]?.items ?? []).map((i) => i.question_id)
      : [],
  );

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to="/exams" className="text-xs font-medium text-blue-600 hover:underline">
            ← Quay lại Danh sách đề thi
          </Link>
          <h2 className="mt-1 text-xl font-bold text-slate-900">{exam.title}</h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={checkingDups}
            onClick={() => {
              if (!dupCheckEnabled) {
                setDupCheckEnabled(true);
              } else {
                void refetchExamDups();
              }
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-orange-200 bg-orange-50 px-3 py-2 text-xs font-medium text-orange-800 hover:bg-orange-100"
          >
            <Copy className="h-3.5 w-3.5" />
            {checkingDups ? "Đang kiểm tra..." : "Kiểm tra trùng câu trong đề"}
          </button>
          <button
            type="button"
            disabled={updateStructure.isPending}
            onClick={() => void handleOpenExamExport()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            <FileDown className="h-4 w-4" />
            Xuất đề
          </button>
        </div>
      </div>

      <div className="flex gap-2 border-b border-slate-200">
        <button
          type="button"
          onClick={() => setActiveTab("structure")}
          className={`border-b-2 px-4 py-2 text-sm font-semibold ${
            activeTab === "structure"
              ? "border-blue-600 text-blue-700"
              : "border-transparent text-slate-600 hover:text-slate-900"
          }`}
        >
          Cấu trúc &amp; Câu hỏi
        </button>
        <button
          type="button"
          disabled={updateStructure.isPending}
          onClick={() => void handleSwitchToVariants()}
          className={`inline-flex items-center gap-1.5 border-b-2 px-4 py-2 text-sm font-semibold disabled:opacity-50 ${
            activeTab === "variants"
              ? "border-blue-600 text-blue-700"
              : "border-transparent text-slate-600 hover:text-slate-900"
          }`}
        >
          <Shuffle className="h-4 w-4" />
          Trộn mã đề (101, 102...)
        </button>
      </div>

      {hasUnsavedStructure && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-950">
          <span className="inline-flex items-center gap-1.5 font-semibold">
            <AlertTriangle className="h-4 w-4 text-amber-600" />
            Bạn có thay đổi cấu trúc/câu hỏi chưa lưu. Hệ thống sẽ tự lưu khi bạn chuyển sang Trộn mã đề hoặc Xuất đề.
          </span>
          <button
            type="button"
            disabled={updateStructure.isPending}
            onClick={() => void handleSaveStructure()}
            className="rounded-lg bg-emerald-600 px-3 py-1 font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            {updateStructure.isPending ? "Đang lưu..." : "Lưu cấu trúc ngay"}
          </button>
        </div>
      )}

      {draftQuestionCount === 0 && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50/70 px-4 py-2.5 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <span>
            Đề thi này hiện chưa có câu hỏi nào. Hãy bấm <strong>Chọn câu hỏi từ kho</strong> ở các phần bên dưới để thêm câu hỏi trước khi trộn mã đề hoặc xuất tệp.
          </span>
        </div>
      )}

      {dupCheckEnabled && examDuplicates && (
        <div
          className={`rounded-lg border px-4 py-2.5 text-xs ${
            examDuplicates.pairs.length > 0
              ? "border-orange-300 bg-orange-50 text-orange-950"
              : "border-emerald-200 bg-emerald-50 text-emerald-800"
          }`}
        >
          {examDuplicates.pairs.length === 0 ? (
            <span>Không phát hiện cặp câu hỏi trùng lặp / gần giống trong đề thi này.</span>
          ) : (
            <div className="space-y-1">
              <div className="flex items-center gap-1.5 font-bold">
                <AlertTriangle className="h-4 w-4 text-orange-600" />
                Phát hiện {examDuplicates.pairs.length} cặp câu hỏi gần giống nhau trong đề:
              </div>
              {examDuplicates.pairs.map((pair, idx) => (
                <div key={idx}>
                  <strong>{pair.question_a_label}</strong> ↔ <strong>{pair.question_b_label}</strong> (
                  {Math.round(pair.similarity * 100)}% - {pair.match_kind})
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {statusMsg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
          {statusMsg}
        </div>
      )}

      {errorMsg && (
        <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {activeTab === "variants" ? (
        <ExamVariantsPanel
          examId={exam.id}
          examTitle={exam.title}
          questionCount={savedQuestionCount}
          onExportVariant={(variant: ExamVariantOut) =>
            setExportModalState({
              open: true,
              targetType: "variant",
              targetId: variant.id,
              targetTitle: `${exam.title} — Mã đề ${variant.variant_code}`,
            })
          }
          onExportBundle={(defaultFormat: ExportJob["format"]) =>
            setExportModalState({
              open: true,
              targetType: "exam_variants_bundle",
              targetId: exam.id,
              targetTitle: `${exam.title} (Trọn bộ mã đề)`,
              defaultFormat,
            })
          }
        />
      ) : (
        <>
          {/* Metadata Form */}
      <form
        onSubmit={handleSaveMeta}
        className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
      >
        <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
          <h3 className="text-sm font-bold text-slate-800 uppercase">Thông tin chung</h3>
          <button
            type="submit"
            disabled={updateExam.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            <Save className="h-3.5 w-3.5" />
            {updateExam.isPending ? "Đang lưu..." : "Lưu thông tin"}
          </button>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-700">Tên đề thi</label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Mã đề</label>
            <input
              type="text"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 font-mono text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Trạng thái</label>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            >
              {Object.entries(EXAM_STATUS_LABELS).map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Môn học</label>
            <input
              type="text"
              value={subjectLabel}
              onChange={(e) => setSubjectLabel(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Khối lớp</label>
            <input
              type="text"
              value={gradeLabel}
              onChange={(e) => setGradeLabel(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Năm học</label>
            <input
              type="text"
              value={schoolYear}
              onChange={(e) => setSchoolYear(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div className="flex gap-2">
            <div className="w-1/2">
              <label className="mb-1 block text-xs font-medium text-slate-700">Phút</label>
              <input
                type="number"
                value={durationMinutes}
                onChange={(e) => setDurationMinutes(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
              />
            </div>
            <div className="w-1/2">
              <label className="mb-1 block text-xs font-medium text-slate-700">Điểm</label>
              <input
                type="number"
                step="0.5"
                value={totalPoints}
                onChange={(e) => setTotalPoints(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
              />
            </div>
          </div>
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-700">Blueprint</label>
            <select
              value={blueprintId}
              onChange={(e) => setBlueprintId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            >
              <option value="">Không gắn blueprint</option>
              {blueprints.map((bp) => (
                <option key={bp.id} value={bp.id}>
                  {bp.name}
                </option>
              ))}
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-700">Thương hiệu</label>
            <select
              value={brandingId}
              onChange={(e) => setBrandingId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            >
              <option value="">Mặc định</option>
              {brandings.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          </div>
          <div className="sm:col-span-4">
            <label className="mb-1 block text-xs font-medium text-slate-700">Ghi chú</label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
        </div>
      </form>

      {/* Structure & Questions */}
      <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-bold text-slate-800 uppercase">
                Cấu trúc phần & Danh sách câu hỏi ({draftQuestionCount} câu)
              </h3>
              {(() => {
                const examTarget = Number(totalPoints) || 0;
                const matchesTarget =
                  missingPointsCount === 0 &&
                  examTarget > 0 &&
                  Math.abs(totalAssignedPoints - examTarget) < 0.01;
                return (
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      matchesTarget
                        ? "bg-emerald-50 text-emerald-800"
                        : "bg-amber-50 text-amber-800"
                    }`}
                  >
                    Tổng điểm đã nhập: {String(totalAssignedPoints).replace(".", ",")} /{" "}
                    {String(examTarget).replace(".", ",")} điểm
                    {missingPointsCount > 0 ? ` · còn ${missingPointsCount} câu chưa nhập điểm` : ""}
                  </span>
                );
              })()}
            </div>
            <p className="text-xs text-slate-500">
              Sắp xếp thứ tự, tự nhập điểm từng câu và khóa đảo vị trí/mệnh đề trước khi lưu.
            </p>
          </div>

          <div className="flex gap-2">
            <button
              type="button"
              onClick={addSection}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Plus className="h-3.5 w-3.5" />
              Thêm phần
            </button>
            <button
              type="button"
              onClick={() => void handleSaveStructure()}
              disabled={updateStructure.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" />
              {updateStructure.isPending ? "Đang lưu..." : "Lưu cấu trúc đề"}
            </button>
          </div>
        </div>

        {sections.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
            Chưa có phần nào trong đề thi. Hãy bấm <strong>Thêm phần</strong> để bắt đầu.
          </div>
        ) : (
          <div className="space-y-4">
            {sections.map((sec, sIdx) => (
              <div key={sIdx} className="space-y-3 rounded-xl border border-slate-200 p-4">
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-12">
                  <div className="sm:col-span-2">
                    <label className="mb-1 block text-[11px] font-medium text-slate-600">
                      Ký hiệu phần
                    </label>
                    <input
                      type="text"
                      value={sec.part_label}
                      onChange={(e) => updateSection(sIdx, { part_label: e.target.value })}
                      className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs font-semibold"
                    />
                  </div>
                  <div className="sm:col-span-4">
                    <label className="mb-1 block text-[11px] font-medium text-slate-600">
                      Tiêu đề phần
                    </label>
                    <input
                      type="text"
                      value={sec.title}
                      onChange={(e) => updateSection(sIdx, { title: e.target.value })}
                      className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                    />
                  </div>
                  <div className="sm:col-span-3">
                    <label className="mb-1 block text-[11px] font-medium text-slate-600">
                      Dạng câu hỏi
                    </label>
                    <select
                      value={sec.question_type}
                      onChange={(e) =>
                        updateSection(sIdx, { question_type: e.target.value as QuestionType })
                      }
                      className="w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
                    >
                      {Object.entries(QUESTION_TYPE_LABELS).map(([k, label]) => (
                        <option key={k} value={k}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="sm:col-span-2">
                    <label className="mb-1 block text-[11px] font-medium text-slate-600">
                      Điểm mục tiêu
                    </label>
                    <input
                      type="number"
                      step="0.25"
                      value={sec.target_points ?? ""}
                      onChange={(e) =>
                        updateSection(sIdx, {
                          target_points: e.target.value ? Number(e.target.value) : null,
                        })
                      }
                      className="w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
                    />
                  </div>
                  <div className="flex items-end justify-end sm:col-span-1">
                    <button
                      type="button"
                      onClick={() => removeSection(sIdx)}
                      className="rounded border border-slate-200 p-1.5 text-red-500 hover:bg-red-50"
                      title="Xóa phần"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                <div>
                  <input
                    type="text"
                    value={sec.instructions ?? ""}
                    onChange={(e) => updateSection(sIdx, { instructions: e.target.value })}
                    placeholder="Hướng dẫn làm bài cho phần này (tùy chọn)..."
                    className="w-full rounded border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs"
                  />
                </div>

                {(sec.items?.length ?? 0) > 0 && (
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50/80 px-3 py-2 text-xs">
                    <span className="font-medium text-slate-700">
                      Điểm phần này:{" "}
                      <strong>
                        {String(
                          Math.round(
                            (sec.items ?? []).reduce(
                              (sum, it) =>
                                sum +
                                (typeof it.points_override === "number" ? it.points_override : 0),
                              0,
                            ) * 100,
                          ) / 100,
                        ).replace(".", ",")}
                      </strong>{" "}
                      điểm
                      {sec.target_points != null
                        ? ` / mục tiêu ${String(sec.target_points).replace(".", ",")} điểm`
                        : ""}
                    </span>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <input
                        type="number"
                        step="0.05"
                        min={0}
                        value={sectionQuickPts[sIdx] ?? ""}
                        onChange={(e) =>
                          setSectionQuickPts((prev) => ({ ...prev, [sIdx]: e.target.value }))
                        }
                        placeholder="Điểm mỗi câu"
                        className="w-28 rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                      />
                      <button
                        type="button"
                        disabled={!sectionQuickPts[sIdx]}
                        onClick={() => {
                          const v = Number(sectionQuickPts[sIdx]);
                          if (Number.isFinite(v) && v >= 0) {
                            applyUniformPointsToSection(sIdx, v);
                          }
                        }}
                        className="rounded border border-blue-200 bg-blue-50 px-2.5 py-1 font-semibold text-blue-700 hover:bg-blue-100 disabled:opacity-45"
                      >
                        Áp dụng cả phần
                      </button>
                      {sec.target_points != null && sec.target_points > 0 && (
                        <button
                          type="button"
                          onClick={() => splitTargetPointsAcrossSection(sIdx)}
                          className="rounded border border-emerald-200 bg-emerald-50 px-2.5 py-1 font-semibold text-emerald-700 hover:bg-emerald-100"
                        >
                          Chia đều {String(sec.target_points).replace(".", ",")}đ
                        </button>
                      )}
                    </div>
                  </div>
                )}

                <div className="space-y-2">
                  {(sec.items ?? []).map((item, iIdx) => (
                    <ExamSectionItemRow
                      key={`${item.question_id}-${iIdx}`}
                      index={iIdx}
                      totalCount={(sec.items ?? []).length}
                      item={item}
                      onMoveUp={() => moveSectionItem(sIdx, iIdx, -1)}
                      onMoveDown={() => moveSectionItem(sIdx, iIdx, 1)}
                      onRemove={() => removeSectionItem(sIdx, iIdx)}
                      isSwapping={Boolean(item.id && swappingItemId === item.id)}
                      onSwap={
                        item.id
                          ? async () => {
                              setErrorMsg(null);
                              setStatusMsg(null);
                              setSwappingItemId(item.id ?? null);
                              try {
                                await swapItem.mutateAsync({
                                  examId: exam.id,
                                  itemId: item.id!,
                                });
                                setStatusMsg("Đã hoán đổi câu hỏi trong phần.");
                              } catch (err) {
                                setErrorMsg(
                                  err instanceof Error
                                    ? err.message
                                    : "Không tìm thấy câu hỏi thay thế phù hợp.",
                                );
                              } finally {
                                setSwappingItemId(null);
                              }
                            }
                          : undefined
                      }
                      onChange={(patch) => updateSectionItem(sIdx, iIdx, patch)}
                    />
                  ))}
                </div>

                <button
                  type="button"
                  onClick={() => setPickerSectionIdx(sIdx)}
                  className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-medium text-blue-700 hover:bg-blue-100"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Chọn câu hỏi từ kho vào Phần {sec.part_label}
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {pickerSectionIdx !== null && (
        <QuestionPickerModal
          key={pickerSectionIdx}
          partLabel={sections[pickerSectionIdx]?.part_label ?? ""}
          initialQuestionType={String(sections[pickerSectionIdx]?.question_type ?? "")}
          activeQuestionIds={activePickerIds}
          flatTax={flatTax}
          onAddQuestion={addQuestionToSection}
          onClose={() => setPickerSectionIdx(null)}
        />
      )}
        </>
      )}

      <ExportModal
        open={exportModalState.open}
        targetType={exportModalState.targetType}
        targetId={exportModalState.targetId || exam.id}
        targetTitle={exportModalState.targetTitle || exam.title}
        defaultBrandingId={brandingId || exam.branding_profile_id}
        defaultFormat={exportModalState.defaultFormat}
        onClose={() => setExportModalState((prev) => ({ ...prev, open: false }))}
      />
    </div>
  );
}
