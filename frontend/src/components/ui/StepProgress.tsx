import { Check } from "lucide-react";

export interface StepItem {
  label: string;
  description?: string;
}

interface StepProgressProps {
  steps: StepItem[];
  currentStep: number;
  className?: string;
}

export function StepProgress({ steps, currentStep, className = "" }: StepProgressProps) {
  return (
    <nav
      aria-label="Tiến trình thực hiện"
      className={`rounded-2xl border border-slate-200/90 bg-white px-4 py-3 shadow-xs ${className}`}
    >
      <ol
        className={`grid grid-cols-1 gap-2.5 ${
          steps.length <= 3 ? "sm:grid-cols-3" : "sm:grid-cols-2 lg:grid-cols-4"
        }`}
      >
        {steps.map((step, idx) => {
          const isCompleted = idx < currentStep;
          const isActive = idx === currentStep;
          return (
            <li
              key={step.label}
              className={`flex items-start gap-2.5 rounded-xl px-3 py-2 transition-colors ${
                isActive
                  ? "bg-indigo-50 ring-1 ring-indigo-200"
                  : isCompleted
                    ? "bg-emerald-50/60 ring-1 ring-emerald-200/70"
                    : "bg-slate-50/80"
              }`}
            >
              <span
                className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                  isCompleted
                    ? "bg-emerald-600 text-white"
                    : isActive
                      ? "bg-indigo-600 text-white"
                      : "bg-slate-200 text-slate-600"
                }`}
              >
                {isCompleted ? <Check className="h-3.5 w-3.5" /> : idx + 1}
              </span>
              <div className="min-w-0">
                <div
                  className={`text-xs font-semibold ${
                    isActive
                      ? "text-indigo-900"
                      : isCompleted
                        ? "text-emerald-900"
                        : "text-slate-600"
                  }`}
                >
                  Bước {idx + 1}: {step.label}
                </div>
                {step.description && (
                  <div className="mt-0.5 text-[11px] text-slate-500">{step.description}</div>
                )}
              </div>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
