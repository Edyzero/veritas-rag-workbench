import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { AskStudioPage } from "./pages/AskStudioPage";
import { CorpusExplorerPage } from "./pages/CorpusExplorerPage";
import { EvaluationDashboardPage } from "./pages/EvaluationDashboardPage";
import { FailureInspectorPage } from "./pages/FailureInspectorPage";
import { QueryHistoryPage } from "./pages/QueryHistoryPage";
import { RetrievalDebuggerPage } from "./pages/RetrievalDebuggerPage";

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<AskStudioPage />} />
          <Route path="/debugger" element={<RetrievalDebuggerPage />} />
          <Route path="/corpus" element={<CorpusExplorerPage />} />
          <Route path="/evaluation" element={<EvaluationDashboardPage />} />
          <Route path="/failures" element={<FailureInspectorPage />} />
          <Route path="/history" element={<QueryHistoryPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
