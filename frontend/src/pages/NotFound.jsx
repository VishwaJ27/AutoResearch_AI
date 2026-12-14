import { useNavigate } from "react-router-dom";
import { FileQuestion, Home } from "lucide-react";
import { Button } from "../components/ui/Button";

export default function NotFound() {
  const navigate = useNavigate();
  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] text-center animate-fade-in">
      <div className="p-5 bg-surface-2 rounded-full mb-5">
        <FileQuestion size={32} className="text-text-muted" />
      </div>
      <h2 className="text-2xl font-semibold text-text-primary mb-2">404 — Not Found</h2>
      <p className="text-sm text-text-secondary max-w-sm mb-6">
        The page you're looking for doesn't exist or has been moved.
      </p>
      <Button icon={Home} onClick={() => navigate("/")}>Go to Dashboard</Button>
    </div>
  );
}
