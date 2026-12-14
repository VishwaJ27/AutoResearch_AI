import { BrowserRouter, Routes, Route } from "react-router-dom";
import { ToastProvider } from "./context/ToastContext";
import { Layout } from "./components/layout/Layout";
import Dashboard    from "./pages/Dashboard";
import NewPaper     from "./pages/NewPaper";
import Projects     from "./pages/Projects";
import Papers       from "./pages/Papers";
import PaperResult  from "./pages/PaperResult";
import SystemStatus from "./pages/SystemStatus";
import Settings     from "./pages/Settings";
import NotFound     from "./pages/NotFound";

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/"              element={<Dashboard />} />
            <Route path="/new"           element={<NewPaper />} />
            <Route path="/projects"      element={<Projects />} />
            <Route path="/projects/:id"  element={<PaperResult />} />
            <Route path="/papers"        element={<Papers />} />
            <Route path="/papers/:jobId" element={<PaperResult />} />
            <Route path="/status"        element={<SystemStatus />} />
            <Route path="/settings"      element={<Settings />} />
            <Route path="*"              element={<NotFound />} />
          </Route>
        </Routes>
      </ToastProvider>
    </BrowserRouter>
  );
}
