import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "@/components/Layout";
import { useEventStream } from "@/hooks/useEventStream";
import { ApplicationsPage } from "@/pages/ApplicationsPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { FiltersPage } from "@/pages/FiltersPage";
import { MonitorPage } from "@/pages/MonitorPage";
import { ProfilePage } from "@/pages/ProfilePage";
import { RunsPage } from "@/pages/RunsPage";
import { SettingsPage } from "@/pages/SettingsPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5000,
      retry: 1,
    },
  },
});

function AppRoutes() {
  const { connected, currentNode, liveLogs, clearLiveLogs } = useEventStream();
  return (
    <Routes>
      <Route
        element={
          <Layout
            connected={connected}
            currentNode={currentNode}
            liveLogs={liveLogs}
            clearLiveLogs={clearLiveLogs}
          />
        }
      >
        <Route path="/" element={<DashboardPage />} />
        <Route path="/applications" element={<ApplicationsPage />} />
        <Route path="/runs" element={<RunsPage />} />
        <Route path="/monitor" element={<MonitorPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/filters" element={<FiltersPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
