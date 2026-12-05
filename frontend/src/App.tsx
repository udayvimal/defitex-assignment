import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Layout from "@/components/Layout";
import { Spinner } from "@/components/ui";
import { AuthProvider } from "@/lib/auth";
import { useAuth } from "@/lib/useAuth";
import Activity from "@/pages/Activity";
import Candidates from "@/pages/Candidates";
import Import from "@/pages/Import";
import Jobs from "@/pages/Jobs";
import Login from "@/pages/Login";
import Pipeline from "@/pages/Pipeline";
import Policies from "@/pages/Policies";

function Routed() {
  const { user, ready } = useAuth();
  if (!ready) {
    return (
      <div className="flex h-dvh items-center justify-center text-zinc-400">
        <Spinner />
      </div>
    );
  }
  if (!user) return <Login />;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/candidates" element={<Candidates />} />
        <Route path="/pipeline" element={<Pipeline />} />
        <Route path="/jobs" element={<Jobs />} />
        <Route path="/import" element={<Import />} />
        <Route path="/policies" element={<Policies />} />
        <Route path="/activity" element={<Activity />} />
        <Route path="*" element={<Navigate to="/candidates" replace />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routed />
      </AuthProvider>
    </BrowserRouter>
  );
}
