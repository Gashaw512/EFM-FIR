import { zodResolver } from "@hookform/resolvers/zod";
import { Lock } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { z } from "zod";

import { buttonPrimary, inputClass } from "../components/ui";
import { errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";

const schema = z.object({
  username: z.string().trim().min(1, "Username is required"),
  password: z.string().min(1, "Password is required"),
});
type FormValues = z.infer<typeof schema>;

export default function Login() {
  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  if (isAuthenticated) return <Navigate to="/" replace />;

  const from = (location.state as { from?: string } | null)?.from ?? "/";

  const onSubmit = async (values: FormValues) => {
    setError(null);
    try {
      await login(values.username, values.password);
      navigate(from, { replace: true });
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-surface px-4">
      <div className="w-full max-w-sm overflow-hidden rounded-lg border border-line bg-white">
        <div className="border-b-4 border-brand-accent bg-brand px-6 py-6 text-white">
          <div className="text-xl font-semibold tracking-wide">EFM-FIR</div>
          <div className="text-sm text-white/80">Enterprise Fraud Incident Registry</div>
          <div className="mt-1 text-xs text-white/60">Enterprise Fraud Management Division</div>
        </div>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4 p-6" noValidate>
          <h1 className="flex items-center gap-2 text-base font-semibold text-ink-strong">
            <Lock size={16} aria-hidden /> Sign in
          </h1>
          {error && (
            <div role="alert" className="rounded-md border border-danger/30 bg-danger/5 px-3 py-2 text-sm text-danger">
              {error}
            </div>
          )}
          <div>
            <label htmlFor="username" className="mb-1 block text-sm font-medium text-ink">
              Username
            </label>
            <input id="username" autoComplete="username" autoFocus className={inputClass} {...register("username")} />
            {errors.username && <p className="mt-1 text-xs text-danger">{errors.username.message}</p>}
          </div>
          <div>
            <label htmlFor="password" className="mb-1 block text-sm font-medium text-ink">
              Password
            </label>
            <input id="password" type="password" autoComplete="current-password" className={inputClass} {...register("password")} />
            {errors.password && <p className="mt-1 text-xs text-danger">{errors.password.message}</p>}
          </div>
          <button type="submit" disabled={isSubmitting} className={`${buttonPrimary} w-full`}>
            {isSubmitting ? "Signing in" : "Sign in"}
          </button>
        </form>
        <div className="border-t border-line bg-surface-alt px-6 py-3 text-center text-xs text-ink-muted">Confidential - Internal Use Only</div>
      </div>
    </div>
  );
}
