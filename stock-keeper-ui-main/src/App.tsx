import { useEffect, useState } from "react";
import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { api, auth, AUTH_EVENT } from "@/lib/api";
import Index from "./pages/Index";
import Login from "./pages/Login";
import NotFound from "./pages/NotFound";

const queryClient = new QueryClient();

function useLoggedIn() {
  const [loggedIn, setLoggedIn] = useState(auth.isLoggedIn());
  useEffect(() => {
    const update = () => {
      setLoggedIn(auth.isLoggedIn());
      queryClient.clear(); // never show one session's data in another
    };
    window.addEventListener(AUTH_EVENT, update);
    return () => window.removeEventListener(AUTH_EVENT, update);
  }, []);
  return loggedIn;
}

// Ask the backend whether a login is needed. null = still checking or backend unreachable.
function useAuthRequired() {
  const [required, setRequired] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.health()
      .then((h) => setRequired(h.auth_required))
      .catch((e: Error) => setError(e.message));
  }, []);
  return { required, error };
}

const App = () => {
  const loggedIn = useLoggedIn();
  const { required, error } = useAuthRequired();

  let content;
  if (error) {
    content = (
      <div className="min-h-screen flex items-center justify-center p-6 text-center">
        <div>
          <p className="font-semibold">{error}</p>
          <p className="text-sm text-muted-foreground mt-2">Start Arsenal with INSTALL_AND_RUN.bat or install_and_run.sh, then reload this page.</p>
        </div>
      </div>
    );
  } else if (required === null) {
    content = <div className="min-h-screen flex items-center justify-center text-muted-foreground">Loading...</div>;
  } else if (required && !loggedIn) {
    content = <Login />;
  } else {
    content = (
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Index showLogout={required} />} />
          {/* ADD ALL CUSTOM ROUTES ABOVE THE CATCH-ALL "*" ROUTE */}
          <Route path="*" element={<NotFound />} />
        </Routes>
      </BrowserRouter>
    );
  }

  return (
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <Toaster />
        <Sonner />
        {content}
      </TooltipProvider>
    </QueryClientProvider>
  );
};

export default App;
