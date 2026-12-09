import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AccessGateModal } from "./components/access/AccessGateModal";
import { AppLayout } from "./components/layout/AppLayout";
import { ErrorBoundary } from "./components/ui";
import { AiSettingsPage } from "./pages/AiSettingsPage";
import { BlueprintsPage } from "./pages/BlueprintsPage";
import { BrandingPage } from "./pages/BrandingPage";
import { CollectionDetailPage } from "./pages/CollectionDetailPage";
import { CollectionsPage } from "./pages/CollectionsPage";
import { ExamDetailPage } from "./pages/ExamDetailPage";
import { ExamsPage } from "./pages/ExamsPage";
import { ExportsPage } from "./pages/ExportsPage";
import { HomePage } from "./pages/HomePage";
import { ImportStagingPage } from "./pages/ImportStagingPage";
import { LatexStudioPage } from "./pages/LatexStudioPage";
import { QuestionEditorPage } from "./pages/QuestionEditorPage";
import { QuestionsPage } from "./pages/QuestionsPage";
import { TaxonomyPage } from "./pages/TaxonomyPage";
import { TemplatesPage } from "./pages/TemplatesPage";
import { UnifiedImportPage } from "./pages/UnifiedImportPage";
import { UserGuidePage } from "./pages/UserGuidePage";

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
