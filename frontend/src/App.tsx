import { lazy } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AccessGateModal } from "./components/access/AccessGateModal";
import { AppLayout } from "./components/layout/AppLayout";
import { ErrorBoundary } from "./components/ui";

const AiSettingsPage = lazy(() =>
  import("./pages/AiSettingsPage").then((m) => ({ default: m.AiSettingsPage })),
);
const BlueprintsPage = lazy(() =>
  import("./pages/BlueprintsPage").then((m) => ({ default: m.BlueprintsPage })),
);
const BrandingPage = lazy(() =>
  import("./pages/BrandingPage").then((m) => ({ default: m.BrandingPage })),
);
const CollectionDetailPage = lazy(() =>
  import("./pages/CollectionDetailPage").then((m) => ({ default: m.CollectionDetailPage })),
);
const CollectionsPage = lazy(() =>
  import("./pages/CollectionsPage").then((m) => ({ default: m.CollectionsPage })),
);
const ExamDetailPage = lazy(() =>
  import("./pages/ExamDetailPage").then((m) => ({ default: m.ExamDetailPage })),
);
const ExamsPage = lazy(() => import("./pages/ExamsPage").then((m) => ({ default: m.ExamsPage })));
const ExportsPage = lazy(() =>
  import("./pages/ExportsPage").then((m) => ({ default: m.ExportsPage })),
);
const HomePage = lazy(() => import("./pages/HomePage").then((m) => ({ default: m.HomePage })));
const ImportStagingPage = lazy(() =>
  import("./pages/ImportStagingPage").then((m) => ({ default: m.ImportStagingPage })),
);
const LatexStudioPage = lazy(() =>
  import("./pages/LatexStudioPage").then((m) => ({ default: m.LatexStudioPage })),
);
const QuestionEditorPage = lazy(() =>
  import("./pages/QuestionEditorPage").then((m) => ({ default: m.QuestionEditorPage })),
);
const QuestionsPage = lazy(() =>
  import("./pages/QuestionsPage").then((m) => ({ default: m.QuestionsPage })),
);
const TaxonomyPage = lazy(() =>
  import("./pages/TaxonomyPage").then((m) => ({ default: m.TaxonomyPage })),
);
const TemplatesPage = lazy(() =>
  import("./pages/TemplatesPage").then((m) => ({ default: m.TemplatesPage })),
);
const UnifiedImportPage = lazy(() =>
  import("./pages/UnifiedImportPage").then((m) => ({ default: m.UnifiedImportPage })),
);
const UserGuidePage = lazy(() =>
  import("./pages/UserGuidePage").then((m) => ({ default: m.UserGuidePage })),
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AccessGateModal />
        <ErrorBoundary>
          <Routes>
            <Route element={<AppLayout />}>
              <Route path="/" element={<HomePage />} />
              <Route path="/guide" element={<UserGuidePage />} />
              <Route path="/latex" element={<LatexStudioPage />} />
              <Route path="/questions" element={<QuestionsPage />} />
              <Route path="/questions/new" element={<QuestionEditorPage />} />
              <Route path="/questions/:id/edit" element={<QuestionEditorPage />} />
              <Route path="/import" element={<UnifiedImportPage />} />
              <Route path="/imports" element={<Navigate to="/import" replace />} />
              <Route path="/imports/:jobId" element={<ImportStagingPage />} />
              <Route path="/ocr" element={<Navigate to="/import" replace />} />
              <Route path="/taxonomy" element={<TaxonomyPage />} />
              <Route path="/blueprints" element={<BlueprintsPage />} />
              <Route path="/templates" element={<TemplatesPage />} />
              <Route path="/exams" element={<ExamsPage />} />
              <Route path="/exams/:id" element={<ExamDetailPage />} />
              <Route path="/collections" element={<CollectionsPage />} />
              <Route path="/collections/:id" element={<CollectionDetailPage />} />
              <Route path="/branding" element={<BrandingPage />} />
              <Route path="/exports" element={<ExportsPage />} />
              <Route path="/settings/ai" element={<AiSettingsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </ErrorBoundary>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
export default App;
