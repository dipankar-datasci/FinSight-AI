import React, { useState } from "react";
import { Eye, EyeOff, Moon, Sun } from "lucide-react";
import { loginAccount, registerAccount, startGuestSession } from "../api";
import { BrandShieldIcon } from "../App";

export default function LoginPage({ registrationEnabled, guestEnabled, theme, onToggleTheme, onAuthenticated }) {
  const [mode, setMode] = useState("login"); // "login" | "register"
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const payload =
        mode === "register"
          ? { email: email.trim(), display_name: displayName.trim(), password }
          : { email: email.trim(), password };
      const res = mode === "register" ? await registerAccount(payload) : await loginAccount(payload);
      onAuthenticated(res);
    } catch (err) {
      setError(err.message || "Authentication failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleGuest = async () => {
    setError("");
    setLoading(true);
    try {
      onAuthenticated(await startGuestSession());
    } catch (err) {
      setError(err.message || "Unable to start a guest session.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-split">
      <section className="auth-left">
        <div className="auth-white-badge">
          <BrandShieldIcon size={70} />
        </div>
        <h1 className="auth-brand-title">FinSight AI</h1>
        <p className="auth-brand-desc">
          Evidence-grounded financial analytics and company report research.
        </p>
      </section>

      <section className="auth-right">
        <div className="auth-theme-corner">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onToggleTheme}
            title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            aria-label="Toggle color theme"
          >
            {theme === "dark" ? <Sun size={13} /> : <Moon size={13} />}
            {theme === "dark" ? "Light" : "Dark"}
          </button>
        </div>

        <div className="auth-box">
          <h2 className="auth-box-heading">{mode === "register" ? "SIGN UP" : "LOGIN"}</h2>

          {error && <div className="alert alert-danger">{error}</div>}

          <form onSubmit={handleSubmit} className="stack-md">
            {mode === "register" && (
              <div className="auth-line-field">
                <label htmlFor="auth-name">Analyst Name</label>
                <div className="auth-line-input-wrap">
                  <input
                    id="auth-name"
                    type="text"
                    className="auth-line-input"
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                    required
                    minLength={1}
                    maxLength={80}
                    autoComplete="name"
                  />
                </div>
              </div>
            )}

            <div className="auth-line-field">
              <label htmlFor="auth-email">Email</label>
              <div className="auth-line-input-wrap">
                <input
                  id="auth-email"
                  type="email"
                  className="auth-line-input"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  autoComplete="email"
                />
              </div>
            </div>

            <div className="auth-line-field">
              <label htmlFor="auth-password">
                Password {mode === "register" && <span className="muted-copy">(min 8 chars)</span>}
              </label>
              <div className="auth-line-input-wrap">
                <input
                  id="auth-password"
                  type={showPassword ? "text" : "password"}
                  className="auth-line-input"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  minLength={mode === "register" ? 8 : 1}
                  maxLength={128}
                  autoComplete={mode === "register" ? "new-password" : "current-password"}
                />
                <button
                  type="button"
                  className="auth-eye-btn"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
            </div>

            <div className="auth-action-row">
              <button type="submit" className="auth-submit-textbtn" disabled={loading}>
                {loading
                  ? mode === "register"
                    ? "CREATING..."
                    : "LOGGING IN..."
                  : mode === "register"
                    ? "SIGN UP"
                    : "LOGIN"}
              </button>

              {registrationEnabled && (
                <button
                  type="button"
                  className="auth-switch-btn"
                  onClick={() => {
                    setMode((m) => (m === "login" ? "register" : "login"));
                    setError("");
                  }}
                >
                  {mode === "login" ? "Signup" : "Login"}
                </button>
              )}
            </div>
          </form>

          {guestEnabled && (
            <div className="stack-md" style={{ marginTop: "20px" }}>
              <button type="button" className="btn btn-primary" disabled={loading} onClick={handleGuest}>
                Explore as Guest
              </button>
              <p className="muted-copy">No account required. Temporary, isolated workspace. Do not enter personal or confidential information.</p>
            </div>
          )}
          <p className="auth-sub-note">
            Historical SEC or fictional demo data · Per-user isolated workspace
          </p>
        </div>
      </section>
    </div>
  );
}
