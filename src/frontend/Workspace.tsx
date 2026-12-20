import React, {
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { request } from "./Session";
import { PdfReview } from "./PdfReview";
import { Trash, type TrashEntry } from "./Trash";

const states = {
  DRAFT: "Chưa đối chiếu",
  REVIEW: "Cần kiểm tra",
  DONE: "Hoàn tất",
};
type Job = {
  id: number;
  label: string;
  vendor: string;
  declared_pos: string[];
  detected_pos: string[];
  status: keyof typeof states;
  run_id: number | null;
  lines: number;
  pending: number;
  processed_at: string | null;
  created_at: string;
};
type Data = { jobs: Job[]; dashboard: Record<string, number> };
type Page =
  | "home"
  | "list"
  | "new"
  | "detail"
  | "edit"
  | "results"
  | "pdf"
  | "trash";
const date = (s: string) =>
  new Date(s).toLocaleString("vi-VN", {
    dateStyle: "short",
    timeStyle: "short",
  });
const metrics = [
  ["total", "Tổng bộ chứng từ"],
  ["processed", "Đã đối chiếu"],
  ["review", "Bộ cần kiểm tra"],
  ["matched", "Dòng khớp"],
  ["mismatched", "Dòng sai lệch"],
  ["missing", "Thiếu / không thấy"],
];

export function Workspace({
  renderResults,
}: {
  renderResults: (id: number) => ReactNode;
}) {
  const [data, setData] = useState<Data>(),
    [page, setPage] = useState<Page>("home");
  const [id, setId] = useState<number>(),
    [query, setQuery] = useState(""),
    [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [separate, setSeparate] = useState(false);
  const job = data?.jobs.find((j) => j.id === id);
  const [trash, setTrash] = useState<TrashEntry[]>([]);
  const [notice, setNotice] = useState("");
  const [draftId, setDraftId] = useState<number>();
  function go(next: Page, target?: number) {
    setNotice("");
    setDraftId(undefined);
    setPage(next);
    setId(target);
    setError("");
    setSeparate(false);
    window.scrollTo(0, 0);
  }
  async function task(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function refresh() {
    setData(await request("/jobs"));
  }
  async function showTrash(message = "") {
    go("trash");
    setNotice(message);
    setTrash([]);
    setTrash(await request("/trash"));
    await refresh();
  }
  function removeJob() {
    if (
      !job ||
      !window.confirm(
        "Đưa bộ " +
          job.label +
          " vào thùng rác? Toàn bộ bản OCR, lần chạy và lịch sử sẽ được ẩn cho đến khi khôi phục.",
      )
    )
      return;
    void task(async () => {
      await request("/jobs/" + job.id, { method: "DELETE" });
      await showTrash("Đã chuyển bộ " + job.label + " vào thùng rác.");
    });
  }
  function purge(item: TrashEntry, label: string) {
    if (item.kind !== "job" || label !== item.label || busy) return;
    void task(async () => {
      await request("/trash/jobs/" + item.id + "/purge", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ label, deleted_at: item.deleted_at }),
      });
      await showTrash("Đã xóa vĩnh viễn bộ " + item.label + ".");
    });
  }
  function restore(item: TrashEntry) {
    const isJob = item.kind === "job";
    void task(async () => {
      const result = await request(
        (isJob ? "/jobs/" : "/extractions/") + item.id + "/restore",
        { method: "POST" },
      );
      setTrash((old) =>
        old.filter((t) => t.id !== item.id || t.kind !== item.kind),
      );
      await refresh();
      go(isJob ? "detail" : "pdf", result.job_id);
      if (!isJob) setDraftId(item.id);
      setNotice(
        "Đã khôi phục " +
          (isJob ? "bộ " + item.label : "bản nháp OCR #" + item.id) +
          ".",
      );
    });
  }
  useEffect(() => {
    void task(refresh);
  }, []);
  function navigate(next: Page, target?: number) {
    go(next, target);
    if (next !== "results") void task(refresh);
  }
  function listJobs(filter = "") {
    setQuery("");
    setStatus(filter);
    navigate("list");
  }
  function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const body = {
      label: f.get("label"),
      vendor: f.get("vendor"),
      declared_pos: String(f.get("pos"))
        .split(/[,;\n]/)
        .map((p) => p.trim())
        .filter(Boolean),
    };
    void task(async () => {
      const saved = await request(job ? "/jobs/" + job.id : "/jobs", {
        method: job ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      await refresh();
      go("detail", saved.id);
    });
  }
  function upload(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!job) return;
    const f = new FormData(e.currentTarget);
    f.set("job_id", String(job.id));
    f.set("label", job.label);
    void task(async () => {
      await request("/runs", { method: "POST", body: f });
      await refresh();
      go("results", job.id);
    });
  }
  const d = data?.dashboard ?? {};
  const pending = (data?.jobs ?? []).reduce((sum, j) => sum + j.pending, 0);
  const list = page === "list",
    home = page === "home";
  const visible = home
    ? (data?.jobs.slice(0, 5) ?? [])
    : (data?.jobs ?? []).filter(
        (j) =>
          (!status ||
            status === j.status ||
            (status === "PROCESSED" && j.run_id)) &&
          [j.label, j.vendor, ...j.declared_pos, ...j.detected_pos].some((x) =>
            x.toLowerCase().includes(query.trim().toLowerCase()),
          ),
      );
  return (
    <>
      <nav className="tabs" aria-label="Điều hướng chính">
        <button
          disabled={busy}
          aria-current={home ? "page" : undefined}
          onClick={() => navigate("home")}
        >
          Tổng quan
        </button>
        <button
          disabled={busy}
          aria-current={!home && page !== "trash" ? "page" : undefined}
          onClick={() => listJobs()}
        >
          Bộ chứng từ
        </button>
        <button
          disabled={busy}
          aria-current={page === "trash" ? "page" : undefined}
          onClick={() => void task(() => showTrash())}
        >
          Thùng rác
        </button>
        {job && (
          <button disabled={busy} onClick={() => navigate("detail", job.id)}>
            › &nbsp;{job.label}
          </button>
        )}
        {(page === "pdf" || page === "results") && (
          <span className="crumb">
            {page === "pdf" ? "Kiểm tra OCR" : "Đối chiếu PO"}
          </span>
        )}
      </nav>
      {page === "results" && job ? (
        renderResults(job.id)
      ) : (
        <main className="workspace">
          {notice && (
            <p role="status" className="suggest">
              {notice}
            </p>
          )}
          {page === "trash" && (
            <Trash
              items={trash}
              busy={busy}
              reload={() => void task(() => showTrash())}
              restore={restore}
              purge={purge}
            />
          )}
          {error && <p role="alert">{error}</p>}
          {busy && <p role="status">Đang xử lý dữ liệu…</p>}
          {(home || list) && (
            <>
              <div className="bar pageTitle">
                <div>
                  <span className="eyebrow">
                    {home ? "Theo dõi xử lý" : "Quản lý hồ sơ"}
                  </span>
                  <h1>{home ? "Tổng quan đối chiếu" : "Bộ chứng từ"}</h1>
                </div>
                <button
                  className="quiet"
                  disabled={busy}
                  onClick={() => void task(refresh)}
                >
                  Làm mới
                </button>
                <button disabled={busy} onClick={() => go("new")}>
                  + Tạo bộ chứng từ
                </button>
              </div>
              {data && home && (
                <>
                  <p>Thống kê theo lần đối chiếu mới nhất của từng bộ.</p>
                  <div className="kpis">
                    {metrics.map(([key, title], i) => (
                      <div key={key}>
                        <span>{title}</span>
                        <strong>{d[key].toLocaleString("vi-VN")}</strong>
                        {i < 3 && (
                          <button
                            className="link"
                            onClick={() =>
                              listJobs(["", "PROCESSED", "REVIEW"][i])
                            }
                          >
                            Xem danh sách →
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                  <section className="overview">
                    <div>
                      <div className="bar">
                        <h2>Kết quả theo dòng</h2>
                        <b>{d.lines} dòng Invoice</b>
                      </div>
                      <div className="track">
                        {["matched", "mismatched", "missing", "uncertain"].map(
                          (k) => (
                            <i
                              key={k}
                              className={k}
                              style={{
                                width: (100 * d[k]) / (d.lines || 1) + "%",
                              }}
                            />
                          ),
                        )}
                      </div>
                      <div className="legend">
                        {[
                          ["matched", "Khớp"],
                          ["mismatched", "Sai lệch"],
                          ["missing", "Thiếu / không thấy"],
                          ["uncertain", "Cần xem"],
                        ].map(([k, t]) => (
                          <span key={k}>
                            <i className={k} />
                            {t} · {d[k]}
                          </span>
                        ))}
                      </div>
                    </div>
                    <div className="queue">
                      <span className="eyebrow">Ngoại lệ chưa xác nhận</span>
                      <h2>
                        {pending.toLocaleString("vi-VN")} dòng · {d.review} bộ
                      </h2>
                      {pending > 0 ? (
                        <button
                          className="link"
                          onClick={() => listJobs("REVIEW")}
                        >
                          Xem bộ cần kiểm tra →
                        </button>
                      ) : (
                        <p>Không còn ngoại lệ chờ xử lý.</p>
                      )}
                    </div>
                  </section>
                </>
              )}
              {data && (
                <section>
                  <div className="bar">
                    {home ? (
                      <>
                        <h2>Bộ gần đây</h2>
                        <button className="link" onClick={() => listJobs()}>
                          Xem tất cả →
                        </button>
                      </>
                    ) : (
                      <>
                        <input
                          type="search"
                          aria-label="Tìm bộ"
                          placeholder="Mã bộ, nhà cung cấp, PO"
                          value={query}
                          onChange={(e) => setQuery(e.target.value)}
                        />
                        <select
                          aria-label="Lọc trạng thái"
                          value={status}
                          onChange={(e) => setStatus(e.target.value)}
                        >
                          <option value="">Mọi trạng thái</option>
                          <option value="PROCESSED">Đã đối chiếu</option>
                          {Object.entries(states).map(([k, t]) => (
                            <option key={k} value={k}>
                              {t}
                            </option>
                          ))}
                        </select>
                        <small>{visible.length} bộ</small>
                      </>
                    )}
                  </div>
                  <div className="scroll">
                    <table>
                      <thead>
                        <tr>
                          {[
                            "Mã bộ",
                            "Nhà cung cấp",
                            "PO",
                            "Dòng",
                            "Trạng thái",
                            "Chờ kiểm tra",
                            "Lần nhập / tạo",
                            "",
                          ].map((t) => (
                            <th key={t}>{t}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {visible.map((j) => (
                          <tr key={j.id} onClick={() => go("detail", j.id)}>
                            <td>
                              <button className="link">{j.label}</button>
                            </td>
                            <td>{j.vendor || "—"}</td>
                            <td className="poCell">
                              {(j.detected_pos.length
                                ? j.detected_pos
                                : j.declared_pos
                              ).join(", ") || "—"}
                            </td>
                            <td>{j.lines}</td>
                            <td>
                              <span className={j.status}>
                                {states[j.status]}
                              </span>
                            </td>
                            <td>{j.run_id ? j.pending : "—"}</td>
                            <td>{date(j.processed_at ?? j.created_at)}</td>
                            <td>
                              {j.run_id && (
                                <button
                                  className="link"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    go("results", j.id);
                                  }}
                                >
                                  Đối chiếu →
                                </button>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {!visible.length && (
                    <p>
                      {data.jobs.length
                        ? "Không có bộ phù hợp."
                        : "Chưa có bộ chứng từ. Chọn Tạo bộ chứng từ để bắt đầu."}
                    </p>
                  )}
                </section>
              )}
            </>
          )}

          {(page === "new" || page === "edit") && (
            <form className="metadata" onSubmit={save}>
              <h1>{job ? "Sửa thông tin bộ" : "Tạo bộ chứng từ"}</h1>
              <p>
                PO khai báo dùng để tìm kiếm và kiểm tra thông tin. Đối chiếu sử
                dụng từng dòng Invoice.
              </p>
              <label>
                Mã bộ
                <input
                  required
                  maxLength={80}
                  name="label"
                  defaultValue={job?.label}
                />
              </label>
              <label>
                Nhà cung cấp
                <input
                  name="vendor"
                  maxLength={200}
                  defaultValue={job?.vendor}
                />
              </label>
              <label>
                PO khai báo (tùy chọn)
                <input
                  name="pos"
                  placeholder="Phân cách nhiều PO bằng dấu phẩy"
                  defaultValue={job?.declared_pos.join(", ")}
                />
              </label>
              <div className="bar">
                <button disabled={busy}>
                  {job ? "Lưu thông tin" : "Tạo bộ"}
                </button>
                <button
                  type="button"
                  className="quiet"
                  disabled={busy}
                  onClick={() => go(job ? "detail" : "list", job?.id)}
                >
                  Hủy
                </button>
              </div>
            </form>
          )}
          {page === "pdf" && job && (
            <PdfReview
              job={job.id}
              initialId={draftId}
              trashed={(id) =>
                void task(() =>
                  showTrash(
                    "Đã chuyển bản nháp OCR #" + id + " vào thùng rác.",
                  ),
                )
              }
              done={() => go("results", job.id)}
            />
          )}
          {page === "detail" && job && (
            <>
              <div className="bar">
                <h1>{job.label}</h1>
                <button
                  disabled={busy}
                  className="quiet"
                  onClick={() => go("edit", job.id)}
                >
                  Sửa thông tin
                </button>
                <button className="danger" disabled={busy} onClick={removeJob}>
                  Xóa bộ
                </button>
                {job.run_id && (
                  <button disabled={busy} onClick={() => go("results", job.id)}>
                    Mở đối chiếu →
                  </button>
                )}
              </div>
              <section>
                <div className="bar">
                  <h2>{job.vendor || "Chưa nhập nhà cung cấp"}</h2>
                  <b className={"badge " + job.status}>{states[job.status]}</b>
                </div>
                <p>PO khai báo · {job.declared_pos.join(", ") || "—"}</p>
                <p>PO từ Invoice · {job.detected_pos.join(", ") || "—"}</p>
                {!!job.run_id &&
                  !!job.declared_pos.length &&
                  [...new Set([...job.declared_pos, ...job.detected_pos])].some(
                    (p) =>
                      !job.declared_pos.includes(p) ||
                      !job.detected_pos.includes(p),
                  ) && (
                    <p className="REVIEW">
                      Danh sách PO khai báo khác Invoice. Kiểm tra trước khi xác
                      nhận.
                    </p>
                  )}
                <p>
                  {job.lines} dòng · {job.pending} dòng ngoại lệ chưa xác nhận ·
                  Tạo lúc {date(job.created_at)}
                </p>
              </section>
              <section className="bar">
                <div style={{ flex: 1 }}>
                  <h2>Invoice và Packing List dạng PDF</h2>
                  <p>Nhận diện loại trang, quét OCR hoặc mở bản nháp đã lưu.</p>
                </div>
                <button disabled={busy} onClick={() => go("pdf", job.id)}>
                  Mở OCR và kiểm tra
                </button>
              </section>
              <form onSubmit={upload}>
                <h2>
                  {job.run_id ? "Nhập phiên bản mới" : "Tải chứng từ Excel"}
                </h2>
                <p>
                  Chọn các file XLSX, tối đa 16 MB mỗi file. Các phiên bản trước
                  được giữ nguyên.
                </p>
                <label>
                  <input
                    type="checkbox"
                    checked={separate}
                    onChange={(e) => setSeparate(e.target.checked)}
                  />{" "}
                  Invoice và Packing List ở hai file riêng
                </label>
                <div className="files" key={String(separate)}>
                  {[
                    [
                      "documents",
                      separate ? "Invoice" : "Invoice + Packing List",
                    ],
                    ...(separate ? [["packing", "Packing List"]] : []),
                    ["d365", "D365 Open PO"],
                    ["ecus", "ECUS Master"],
                  ].map(([k, title]) => (
                    <label key={k}>
                      {title}
                      <input required type="file" name={k} accept=".xlsx" />
                    </label>
                  ))}
                </div>
                <button disabled={busy}>Nhập và đối chiếu</button>
              </form>
            </>
          )}
        </main>
      )}
    </>
  );
}
