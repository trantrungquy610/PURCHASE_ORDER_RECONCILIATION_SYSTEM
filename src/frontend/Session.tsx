import React, { type FormEvent, type ReactNode, useEffect, useState } from "react";

export async function request(path: string, init?: RequestInit) {
  const response = await fetch("/api" + path, init);
  if (response.status === 401 && path !== "/session")
    window.dispatchEvent(new Event("expired"));
  if (response.status === 204) return;
  const data = await response.json();
  if (!response.ok)
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Kiểm tra lại thông tin đã nhập.",
    );
  return data;
}

export function Session({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<string | null>(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    const expire = () => {
      setUser(null);
      setError("Phiên đã hết hạn. Vui lòng đăng nhập lại.");
    };
    window.addEventListener("expired", expire);
    request("/session")
      .then((r) => setUser(r.username))
      .catch(() => setUser(null));
    return () => window.removeEventListener("expired", expire);
  }, []);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const body = Object.fromEntries(new FormData(e.currentTarget));
    setBusy(true);
    setError("");
    try {
      const result = await request("/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      setUser(result.username);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  if (user === undefined) return <main>Đang mở SPOX…</main>;
  if (!user)
    return (
      <div className="login">
        <form onSubmit={submit}>
          <b>SPOX</b>
          <h1>Đăng nhập</h1>
          <p>Quản lý chứng từ và đối chiếu đơn mua hàng</p>
          <label>
            Tên đăng nhập
            <input
              required
              name="username"
              autoComplete="username"
              defaultValue="admin"
            />
          </label>
          <label>
            Mật khẩu
            <input
              type="password"
              required
              name="password"
              autoComplete="current-password"
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <button disabled={busy}>
            {busy ? "Đang đăng nhập…" : "Đăng nhập"}
          </button>
        </form>
      </div>
    );
  return (
    <>
      <header>
        <b>SPOX</b>
        <span>Đối chiếu đơn mua hàng</span>
        <small>{user}</small>
        <button
          onClick={async () => {
            try {
              await request("/session", { method: "DELETE" });
              setError("");
              setUser(null);
            } catch {
              window.alert("Chưa thể đăng xuất. Kiểm tra kết nối.");
            }
          }}
        >
          Đăng xuất
        </button>
      </header>
      {children}
    </>
  );
}
