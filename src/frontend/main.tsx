import { Workspace } from "./Workspace";
import React, { useEffect, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
import { Editor } from "./Editor";
import { Mapping, type MappingData } from "./Mapping";
import { PdfSummary, type Summary } from "./PdfSummary";
import { Session, request } from "./Session";
import { packingReferences } from "./packingReferences";

type Run = { id: number; job_id: number; label: string; vendor: string };
export type Source = {
  ocr?: Record<string, { box: number[] }>;
  page?: number;
  file?: number;
  file_sheet?: number;
  sheet: number;
  row: number;
  data: Record<string, string>;
  formulas: Record<string, string>;
};
export type Row = {
  sheet_no: number;
  row_no: number;
  status: string;
  selected_line: string | null;
  checks: Record<string, string>;
  history: {
    decision: string;
    actor: string;
    note: string;
    created_at: string;
  }[];
  evidence: {
    invoice: Source;
    packing: Source[];
    ecus: Source[];
    suggestions?: {
      item: string;
      line: string;
      unit: string;
      currency: string;
      similarity: number;
      ecus_count: number;
      equal_numbers: string[];
    }[];
    converted?: Record<
      string,
      {
        unit: string;
        target: string;
        qty: string;
        price?: string;
        factor: string;
      }
    >;
    d365: { sources: Source[]; conflicts: string[] }[];
  };
};
export type Report = {
  pdf_summary?: Summary;
  id: number;
  packing_rows: Source[];
  manifest: MappingData & {
    extraction_id?: number;
    pages?: { size?: number[]; kind: string; file: number; page: number }[];
    revision?: {
      parent: number;
      actor: string;
      note: string;
      changes: {
        kind: string;
        sheet: number;
        row: number;
        field: string;
        before: unknown;
        after: unknown;
      }[];
    };
  };
  rows: Row[];
  warnings: { conflicting_lines: number; unpaired_packing: number };
};
const labels: Record<string, string> = {
  MATCH: "Khớp",
  MISMATCH: "Sai lệch",
  MISSING: "Thiếu",
  REVIEW: "Cần xem",
  NOT_FOUND: "Không tìm thấy",
};
const names: Record<string, string> = {
  po: "PO",
  line: "Dòng D365",
  ecus: "Mã ECUS",
  hs: "HS",
  customs: "Mã HQ",
  hq_unit: "ĐVT HQ",
  packing: "Packing List",
  independent_pl: "PL tham chiếu sheet khác",
  pl_unit: "Đơn vị PL",
  pl_qty: "Số lượng PL",
  qty: "Số lượng",
  price: "Đơn giá",
  amount: "Thành tiền",
  currency: "Tiền tệ",
  arithmetic: "SL × giá",
  unit: "Đơn vị",
  mfg: "MFG Part Number",
};
const confirmed = (r: Row) => r.history.at(-1)?.decision === "CONFIRM";
const pending = (r: Row) => r.status !== "MATCH" && !confirmed(r);
async function api(url: string, init?: RequestInit) {
  return request("/runs" + url, init);
}
function App({ jobId }: { jobId: number }) {
  const [runs, setRuns] = useState<Run[]>([]),
    [report, setReport] = useState<Report>();
  const [filter, setFilter] = useState(""),
    [query, setQuery] = useState(""),
    [current, setCurrent] = useState<Row>();
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const run = runs.find((r) => r.id === report?.id);
  const latest = runs.find((r) => r.job_id === run?.job_id)?.id === report?.id;
  const revision = report?.manifest.revision;
  async function task(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  async function load(id?: number) {
    const all: Run[] = (await api("")).filter((r: Run) => r.job_id === jobId);
    setRuns(all);
    setCurrent(undefined);
    setFilter("");
    setQuery("");
    if (all.length) setReport(await api("/" + (id ?? all[0].id)));
  }
  useEffect(() => {
    void task(() => load());
  }, []);
  function review(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!current || !report) return;
    const body = Object.fromEntries(new FormData(e.currentTarget));
    void task(async () => {
      await api(
        "/" +
          report.id +
          "/rows/" +
          current.sheet_no +
          "/" +
          current.row_no +
          "/reviews",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
      );
      const next: Report = await api("/" + report.id);
      setReport(next);
      setCurrent(
        next.rows.find(
          (r) => r.sheet_no === current.sheet_no && r.row_no === current.row_no,
        ),
      );
    });
  }
  const rows = report?.rows ?? [];
  const pl = current?.evidence.packing[0];
  const references =
    current?.checks.independent_pl === "REVIEW" && pl && report
      ? packingReferences(pl, report.manifest)
      : [];
  function rerun(body: object) {
    if (!current || !report) return;
    void task(async () => {
      const saved = await api("/" + report.id + "/rerun", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const next: Report = await api("/" + saved.id);
      setRuns((await api("")).filter((r: Run) => r.job_id === jobId));
      setReport(next);
      setFilter("");
      setQuery("");
      setCurrent(
        next.rows.find(
          (r) => r.sheet_no === current.sheet_no && r.row_no === current.row_no,
        ),
      );
      document.querySelector("aside")?.scrollTo(0, 0);
    });
  }
  const shown = rows.filter(
    (r) =>
      (!filter ||
        (filter === "PENDING" && pending(r)) ||
        (filter.startsWith("check-") &&
          r.checks[filter.slice(6)] !== "MATCH") ||
        filter === r.status ||
        (filter === "OPEN" && !confirmed(r))) &&
      (
        r.evidence.invoice.data.po +
        " " +
        r.evidence.invoice.data.item +
        " " +
        (r.selected_line ?? "")
      ).includes(query.toUpperCase().trim()),
  );
  return (
    <>
      <main className="workspace">
        <div className="bar">
          <h1>Đối chiếu PO</h1>
          {!!runs.length && (
            <>
              <select
                aria-label="Lần chạy"
                disabled={busy}
                value={report?.id}
                onChange={(e) => {
                  const id = +e.target.value;
                  void task(() => load(id));
                }}
              >
                {runs.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.label} · Lần #{r.id}
                  </option>
                ))}
              </select>
            </>
          )}
        </div>
        {error && <p role="alert">{error}</p>}
        {busy && <p role="status">Đang xử lý dữ liệu…</p>}
        {report && (
          <>
            <p className="runInfo">
              Bộ <b>{run?.label}</b> · Nhà cung cấp khai báo{" "}
              <b>{run?.vendor || "Chưa nhập"}</b> ·{" "}
              {report.manifest.extraction_id ? "PDF" : "Excel"} ·{" "}
              {latest ? "Mới nhất" : "Lịch sử"}
            </p>
            <Mapping key={report.id} report={report} open={setCurrent} />
            {report.pdf_summary && (
              <PdfSummary
                summary={report.pdf_summary}
                checks={rows.map((r) => r.checks)}
                open={(key) => {
                  setFilter("check-" + key);
                  setQuery("");
                  document
                    .querySelector(".resultsTable")
                    ?.scrollIntoView({ block: "nearest" });
                }}
              />
            )}
            {revision && (
              <details className="audit">
                <summary>
                  Chạy lại từ #{revision.parent} · {revision.changes.length}{" "}
                  điều chỉnh · {revision.actor}
                </summary>
                <p>{revision.note}</p>
                {revision.changes.map((c, i) => (
                  <p key={i}>
                    {c.kind} {c.sheet}/{c.row} · {c.field} ·{" "}
                    {JSON.stringify(c.before)} → {JSON.stringify(c.after)}
                  </p>
                ))}
              </details>
            )}
            <div className="stats">
              {[
                ["", "Dòng Invoice"],
                ["REVIEW", "Cần xem"],
                ["NOT_FOUND", "Không tìm thấy"],
                ["PENDING", "Ngoại lệ chưa xác nhận"],
              ].map(([key, title]) => (
                <button
                  className={filter === key ? "active" : ""}
                  key={key}
                  aria-pressed={filter === key}
                  onClick={() => {
                    setFilter(key);
                    setQuery("");
                  }}
                >
                  {title}
                  <strong>
                    {
                      rows.filter(
                        (r) =>
                          !key ||
                          r.status === key ||
                          (key === "PENDING" && pending(r)),
                      ).length
                    }
                  </strong>
                </button>
              ))}
            </div>
            <p>
              {new Set(rows.map((r) => r.evidence.invoice.data.po)).size} PO ·{" "}
              {report.warnings.conflicting_lines} khóa xung đột trong toàn bộ
              D365 · {report.warnings.unpaired_packing} dòng PL ngoài Invoice
            </p>
            <section className="resultsTable">
              <div className="bar">
                <input
                  aria-label="Tìm dòng đối chiếu"
                  type="search"
                  placeholder="PO, Line hoặc mã hàng"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
                <select
                  aria-label="Trạng thái"
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                >
                  <option value="">Mọi trạng thái</option>
                  <option value="OPEN">Chưa xác nhận</option>
                  <option value="PENDING">Ngoại lệ chưa xác nhận</option>
                  {[
                    "line",
                    "po",
                    "ecus",
                    "packing",
                    "amount",
                    "arithmetic",
                  ].map((k) => (
                    <option key={k} value={"check-" + k}>
                      Chưa khớp {k === "line" ? "Line" : names[k]}
                    </option>
                  ))}
                  {Object.entries(labels).map(([k, v]) => (
                    <option value={k} key={k}>
                      {v}
                    </option>
                  ))}
                </select>
                {(filter || query) && (
                  <button
                    className="link"
                    onClick={() => {
                      setFilter("");
                      setQuery("");
                    }}
                  >
                    Xóa bộ lọc
                  </button>
                )}
                <small aria-live="polite">
                  {shown.length} / {rows.length} dòng
                </small>
              </div>
              <div className="scroll">
                <table>
                  <thead>
                    <tr>
                      {[
                        "Hàng",
                        "PO",
                        "Line",
                        "Mã hàng",
                        "SL",
                        "ĐVT",
                        "Thành tiền",
                        "Kết quả",
                        "Review",
                      ].map((s) => (
                        <th key={s}>{s}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {shown.map((r) => {
                      const a = r.evidence.invoice.data;
                      return (
                        <tr
                          key={r.sheet_no + "-" + r.row_no}
                          onClick={() => setCurrent(r)}
                        >
                          <td>
                            {r.evidence.invoice.page
                              ? "Tr. " + r.evidence.invoice.page + " / "
                              : ""}
                            {r.row_no}
                          </td>
                          <td>{a.po}</td>
                          <td>{r.selected_line ?? "—"}</td>
                          <td>
                            <button className="link">
                              {a.item || "Xem dòng"}
                            </button>
                          </td>
                          <td>{a.qty}</td>
                          <td>{a.unit}</td>
                          <td>
                            {a.amount} {a.currency}
                          </td>
                          <td>
                            <span className={r.status}>{labels[r.status]}</span>
                          </td>
                          <td>{confirmed(r) ? "Đã xác nhận" : "Xem →"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              {!shown.length && <p>Không có dòng phù hợp.</p>}
            </section>
          </>
        )}
        {current && report && (
          <div className="shade" onClick={() => setCurrent(undefined)}>
            <aside onClick={(e) => e.stopPropagation()}>
              <div className="bar rowTitle">
                <h2>
                  Lần #{report.id} · Hàng {current.row_no} ·{" "}
                  {labels[current.status]}
                </h2>
                <button onClick={() => setCurrent(undefined)}>Đóng</button>
              </div>
              <h3>{current.evidence.invoice.data.item}</h3>
              <p>
                PO {current.evidence.invoice.data.po || "—"} · Line{" "}
                {current.selected_line || "Chưa ghép"} ·{" "}
                {current.evidence.invoice.data.description || "Chưa có mô tả"}
              </p>
              {Object.entries(current.evidence.converted ?? {}).map(
                ([side, c]) => (
                  <p key={side} className="suggest">
                    Invoice → {side === "packing" ? "PL" : "D365"} · 1 {c.unit}{" "}
                    = {c.factor} {c.target} · SL {c.qty ?? "—"} {c.target}{" "}
                    {c.price && " · Đơn giá " + c.price}
                  </p>
                ),
              )}
              {error && <p role="alert">{error}</p>}
              <div className="checks">
                {Object.entries(current.checks)
                  .filter(([k]) => k !== "independent_pl" || !references.length)
                  .map(([k, v]) => (
                    <span key={k} className={v}>
                      {names[k] ?? k} · {labels[v]}
                    </span>
                  ))}
              </div>
              {pl && references.length > 0 && (
                <div className="plReferences REVIEW">
                  <strong>Kiểm tra nguồn dữ liệu PL · Cần xem</strong>
                  <p>
                    Nếu PL lấy dữ liệu từ Invoice, hai bên có thể khớp dù chưa
                    được kiểm chứng độc lập. Hãy kiểm tra công thức gốc trên
                    sheet {pl.file_sheet ?? pl.sheet} của Packing List.
                  </p>
                  <ul>
                    {references.map(({ key, field, cell, formula, source }) => (
                      <li key={key}>
                        <b>{field}</b>
                        <span>
                          <code>PL {cell}</code>
                          {source ? " lấy từ " : " có công thức "}
                          <code>{source ?? formula}</code>
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <div className="scroll">
                <table>
                  <thead>
                    <tr>
                      {[
                        "Nguồn",
                        "Trang hoặc sheet / hàng",
                        "SL",
                        "ĐVT",
                        "Đơn giá",
                        "Tiền",
                        "Loại tiền",
                        "Line",
                        "Mã hàng",
                        "MFG Part",
                        "Tên hàng",
                        "Manufacturer ID",
                      ].map((t) => (
                        <th key={t}>{t}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      current.evidence.invoice,
                      ...current.evidence.packing,
                      ...current.evidence.d365.flatMap((d) => d.sources),
                    ].map((s, i) => (
                      <tr key={i}>
                        <td>
                          {i === 0
                            ? "Invoice"
                            : i <= current.evidence.packing.length
                              ? "PL"
                              : "D365"}
                        </td>
                        <td>
                          {s.page
                            ? "PDF " + s.file + " · tr. " + s.page
                            : s.sheet}{" "}
                          / {s.row}
                        </td>
                        {[
                          "qty",
                          "unit",
                          "price",
                          "amount",
                          "currency",
                          "line",
                          "item",
                          "mfg",
                          "name",
                          "manufacturer",
                        ].map((k) => (
                          <td
                            key={k}
                            className={
                              i === 0
                                ? undefined
                                : current.checks[
                                    i <= current.evidence.packing.length
                                      ? "pl_" + k
                                      : k
                                  ]
                            }
                          >
                            {s.data[k] || "—"}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {current.evidence.ecus.map((s) => (
                <div className="suggest" key={s.sheet + "-" + s.row}>
                  <b>
                    ECUS ·{" "}
                    {s.data.local_name || s.data.description || s.data.item}
                  </b>
                  <p>
                    HS {s.data.hs || "—"} · Mã HQ {s.data.customs || "—"} · ĐVT
                    HQ {s.data.hq_unit || "—"}
                  </p>
                  <p>
                    AX UOM {s.data.ax || "—"} · Quy đổi theo nguồn{" "}
                    {s.data.factor || "—"} · ĐVT 2 {s.data.dvt2 || "—"}
                  </p>
                </div>
              ))}
              <details>
                <summary>Nguồn, công thức và ứng viên</summary>
                <pre>{JSON.stringify(current.evidence, null, 2)}</pre>
              </details>
              {latest ? (
                <Editor
                  key={
                    report.id + "-" + current.sheet_no + "-" + current.row_no
                  }
                  row={current}
                  report={report}
                  busy={busy}
                  save={rerun}
                />
              ) : (
                <p>Mở phiên bản mới nhất của bộ để chỉnh sửa và chạy lại.</p>
              )}
              <form key={current.history.length} onSubmit={review}>
                <h2>Ghi nhận review</h2>
                <p>Xác nhận giữ nguyên kết quả do hệ thống tính.</p>
                <label>
                  Lý do
                  <input required name="note" maxLength={500} />
                </label>
                <input
                  type="hidden"
                  name="decision"
                  value={confirmed(current) ? "REOPEN" : "CONFIRM"}
                />
                <button disabled={busy}>
                  {confirmed(current) ? "Mở lại" : "Xác nhận đã xem"}
                </button>
              </form>
              {current.history.map((v, i) => (
                <p key={i}>
                  {new Date(v.created_at).toLocaleString("vi-VN")} · {v.actor} ·{" "}
                  {v.decision} · {v.note}
                </p>
              ))}
            </aside>
          </div>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <Session>
    <Workspace renderResults={(id) => <App key={id} jobId={id} />} />
  </Session>,
);
