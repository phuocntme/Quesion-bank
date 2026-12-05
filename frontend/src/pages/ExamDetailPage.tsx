import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowDown,
  ArrowUp,
  ChevronDown,
  ChevronUp,
  FileDown,
  Plus,
  Save,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { Link, useParams } from "react-router-dom";
import {
  useBlueprints,
  useBrandingProfiles,
  useExam,
  useQuestion,
  useQuestions,
  useTaxonomyTree,
  useUpdateExam,
  useUpdateExamStructure,
} from "../api/hooks";
import type { ExamItem, ExamSection, Question, QuestionType } from "../api/types";
import { ExportModal } from "../components/export/ExportModal";
import { QuestionCardBody } from "../components/questions/QuestionCardView";
import {
  COGNITIVE_LEVEL_LABELS,
  EXAM_STATUS_LABELS,
  flattenTaxonomyTree,
  QUESTION_TYPE_LABELS,
} from "../utils/labels";

interface ExamSectionItemRowProps {
  index: number;
  totalCount: number;
  item: ExamItem;
  onMoveUp: () => void;
  onMoveDown: () => void;
  onRemove: () => void;
  onChange: (patch: Partial<ExamItem>) => void;
}

function ExamSectionItemRow({
  index,
  totalCount,
  item,
  onMoveUp,
  onMoveDown,
  onRemove,
  onChange,
}: ExamSectionItemRowProps) {
  const [expanded, setExpanded] = useState(false);
  const { data: q } = useQuestion(item.question_id);

  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded bg-slate-900 px-2 py-0.5 font-semibold text-white">
            Câu {index + 1}
          </span>
          {q?.code && (
            <span className="rounded bg-slate-200 px-1.5 py-0.5 font-mono text-slate-800">
              {q.code}
            </span>
          )}
          {q && (
            <>
              <span className="rounded bg-blue-50 px-2 py-0.5 font-medium text-blue-700">
                {QUESTION_TYPE_LABELS[q.question_type] ?? q.question_type}
              </span>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">
                {COGNITIVE_LEVEL_LABELS[q.cognitive_level] ?? q.cognitive_level}
              </span>
            </>
          )}
          <span className="max-w-md truncate text-slate-600">
            {q?.search_text || q?.source_label || item.question_id}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="inline-flex items-center gap-1">
            <span className="text-slate-600">Điểm:</span>
            <input
              type="number"
              step="0.05"
              min={0}
              value={item.points_override ?? ""}
              onChange={(e) =>
                onChange({ points_override: e.target.value ? Number(e.target.value) : null })
              }
              placeholder="Mặc định"
              className="w-16 rounded border border-slate-300 bg-white px-1.5 py-0.5"
            />
          </label>

          <label className="inline-flex items-center gap-1 text-slate-700">
            <input
              type="checkbox"
              checked={Boolean(item.lock_position)}
              onChange={(e) => onChange({ lock_position: e.target.checked })}
            />
            Khóa vị trí
          </label>

          <label className="inline-flex items-center gap-1 text-slate-700">
            <input
              type="checkbox"
              checked={Boolean(item.lock_inner_shuffle)}
              onChange={(e) => onChange({ lock_inner_shuffle: e.target.checked })}
            />
            Khóa đảo ý
          </label>

          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="inline-flex items-center gap-0.5 rounded border border-slate-300 bg-white px-2 py-0.5 text-slate-700 hover:bg-slate-100"
          >
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            {expanded ? "Ẩn đề" : "Xem KaTeX"}
          </button>

          <button
            type="button"
            disabled={index === 0}
            onClick={onMoveUp}
            className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
            title="Di chuyển lên"
          >
            <ArrowUp className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            disabled={index >= totalCount - 1}
            onClick={onMoveDown}
            className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
            title="Di chuyển xuống"
          >
            <ArrowDown className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onRemove}
            className="rounded border border-slate-200 bg-white p-1 text-red-500 hover:bg-red-50"
            title="Gỡ câu hỏi"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {expanded && q && (
        <div className="mt-3 rounded-lg border border-slate-200 bg-white p-3">
          <QuestionCardBody
            questionType={q.question_type}
            stemBlocks={q.stem_blocks}
            payload={q.payload_json}
            solutionBlocks={q.solution_blocks}
            showSolution={true}
          />
        </div>
      )}
    </div>
  );
}

const PART_ROMAN = ["I", "II", "III", "IV", "V", "VI"];

export function ExamDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: exam, isLoading, isError, error } = useExam(id);
  const { data: blueprints = [] } = useBlueprints();
  const { data: brandings = [] } = useBrandingProfiles();
  const { data: tree = [] } = useTaxonomyTree();
  const flatTax = useMemo(() => flattenTaxonomyTree(tree), [tree]);

  const updateExam = useUpdateExam();
  const updateStructure = useUpdateExamStructure();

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
  const [showExport, setShowExport] = useState(false);

  const [pickerSectionIdx, setPickerSectionIdx] = useState<number | null>(null);
  const [pickerSearch, setPickerSearch] = useState("");
  const [debouncedPickerSearch, setDebouncedPickerSearch] = useState("");
  const [pickerType, setPickerType] = useState("");
  const [pickerLevel, setPickerLevel] = useState("");
  const [pickerTaxId, setPickerTaxId] = useState("");
  const [pickerPage, setPickerPage] = useState(1);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedPickerSearch(pickerSearch), 250);
    return () => window.clearTimeout(t);
  }, [pickerSearch]);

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

  const { data: pickerQuestions, isLoading: isLoadingPicker } = useQuestions({
    q: debouncedPickerSearch || undefined,
    question_type: pickerType || undefined,
    cognitive_level: pickerLevel || undefined,
    taxonomy_node_id: pickerTaxId || undefined,
    page: pickerPage,
    page_size: 10,
  });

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

  async function handleSaveStructure() {
    if (!exam) return;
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
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Lưu cấu trúc đề thi thất bại.");
    }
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

  function openQuestionPicker(secIdx: number) {
    const sec = sections[secIdx];
    setPickerSectionIdx(secIdx);
    setPickerType(sec ? String(sec.question_type) : "");
    setPickerPage(1);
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

  const activePickerIds = new Set(
    pickerSectionIdx !== null
      ? (sections[pickerSectionIdx]?.items ?? []).map((i) => i.question_id)
      : [],
  );
  const pickerTotalPages = pickerQuestions
    ? Math.max(1, Math.ceil(pickerQuestions.total / pickerQuestions.page_size))
    : 1;

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to="/exams" className="text-xs font-medium text-blue-600 hover:underline">
            ← Quay lại Danh sách đề thi
          </Link>
          <h2 className="mt-1 text-xl font-bold text-slate-900">{exam.title}</h2>
        </div>

        <button
          type="button"
          onClick={() => setShowExport(true)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          <FileDown className="h-4 w-4" />
          Xuất đề
        </button>
      </div>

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
            <h3 className="text-sm font-bold text-slate-800 uppercase">
              Cấu trúc phần & Danh sách câu hỏi ({sections.reduce((acc, s) => acc + (s.items?.length ?? 0), 0)} câu)
            </h3>
            <p className="text-xs text-slate-500">
              Sắp xếp thứ tự, tùy chỉnh điểm từng câu và khóa đảo vị trí/mệnh đề trước khi lưu.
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
                      onChange={(patch) => updateSectionItem(sIdx, iIdx, patch)}
                    />
                  ))}
                </div>

                <button
                  type="button"
                  onClick={() => openQuestionPicker(sIdx)}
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

      {/* Question Picker Modal */}
      {pickerSectionIdx !== null && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
              <h3 className="text-base font-bold text-slate-900">
                Chọn câu hỏi vào Phần {sections[pickerSectionIdx]?.part_label}
              </h3>
              <button
                type="button"
                onClick={() => setPickerSectionIdx(null)}
                className="rounded p-1 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="grid grid-cols-1 gap-2 border-b border-slate-200 bg-slate-50 p-3 sm:grid-cols-4">
              <div className="relative">
                <Search className="pointer-events-none absolute top-2 left-2.5 h-3.5 w-3.5 text-slate-400" />
                <input
                  type="text"
                  value={pickerSearch}
                  onChange={(e) => {
                    setPickerSearch(e.target.value);
                    setPickerPage(1);
                  }}
                  placeholder="Tìm nội dung..."
                  className="w-full rounded border border-slate-300 bg-white py-1 pr-2 pl-8 text-xs"
                />
              </div>
              <select
                value={pickerType}
                onChange={(e) => {
                  setPickerType(e.target.value);
                  setPickerPage(1);
                }}
                className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
              >
                <option value="">Tất cả dạng</option>
                {Object.entries(QUESTION_TYPE_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
              <select
                value={pickerLevel}
                onChange={(e) => {
                  setPickerLevel(e.target.value);
                  setPickerPage(1);
                }}
                className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
              >
                <option value="">Tất cả mức độ</option>
                {Object.entries(COGNITIVE_LEVEL_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
              <select
                value={pickerTaxId}
                onChange={(e) => {
                  setPickerTaxId(e.target.value);
                  setPickerPage(1);
                }}
                className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
              >
                <option value="">Tất cả chuyên đề</option>
                {flatTax.map((n) => (
                  <option key={n.id} value={n.id}>
                    {n.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex-1 space-y-3 overflow-y-auto p-4">
              {isLoadingPicker ? (
                <p className="text-center text-sm text-slate-500">Đang tìm câu hỏi...</p>
              ) : !pickerQuestions || pickerQuestions.items.length === 0 ? (
                <p className="text-center text-sm text-slate-500">Không có câu hỏi khớp bộ lọc.</p>
              ) : (
                pickerQuestions.items.map((q) => {
                  const alreadyIn = activePickerIds.has(q.id);
                  return (
                    <div
                      key={q.id}
                      className="rounded-lg border border-slate-200 bg-white p-3 text-sm"
                    >
                      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5 text-xs">
                          {q.code && (
                            <span className="rounded bg-slate-900 px-1.5 py-0.5 font-mono text-white">
                              {q.code}
                            </span>
                          )}
                          <span className="rounded bg-blue-50 px-2 py-0.5 font-medium text-blue-700">
                            {QUESTION_TYPE_LABELS[q.question_type] ?? q.question_type}
                          </span>
                          <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">
                            {COGNITIVE_LEVEL_LABELS[q.cognitive_level] ?? q.cognitive_level}
                          </span>
                          {q.source_label && (
                            <span className="text-slate-500">{q.source_label}</span>
                          )}
                        </div>
                        <button
                          type="button"
                          disabled={alreadyIn}
                          onClick={() => addQuestionToSection(q)}
                          className={`rounded-lg px-3 py-1 text-xs font-semibold ${
                            alreadyIn
                              ? "bg-emerald-50 text-emerald-700"
                              : "bg-blue-600 text-white hover:bg-blue-700"
                          }`}
                        >
                          {alreadyIn ? "Đã có trong phần" : "+ Chọn"}
                        </button>
                      </div>
                      <QuestionCardBody
                        questionType={q.question_type}
                        stemBlocks={q.stem_blocks}
                        payload={q.payload_json}
                        solutionBlocks={q.solution_blocks}
                        showSolution={false}
                      />
                    </div>
                  );
                })
              )}
            </div>

            <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-5 py-3 text-xs">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={pickerPage <= 1}
                  onClick={() => setPickerPage((p) => p - 1)}
                  className="rounded border border-slate-300 bg-white px-2.5 py-1 disabled:opacity-40"
                >
                  Trước
                </button>
                <span>
                  Trang {pickerPage} / {pickerTotalPages}
                </span>
                <button
                  type="button"
                  disabled={pickerPage >= pickerTotalPages}
                  onClick={() => setPickerPage((p) => p + 1)}
                  className="rounded border border-slate-300 bg-white px-2.5 py-1 disabled:opacity-40"
                >
                  Sau
                </button>
              </div>
              <button
                type="button"
                onClick={() => setPickerSectionIdx(null)}
                className="rounded-lg bg-slate-900 px-4 py-1.5 text-xs font-medium text-white"
              >
                Xong
              </button>
            </div>
          </div>
        </div>
      )}

      <ExportModal
        open={showExport}
        targetType="exam"
        targetId={exam.id}
        targetTitle={exam.title}
        defaultBrandingId={brandingId || exam.branding_profile_id}
        onClose={() => setShowExport(false)}
      />
    </div>
  );
}
