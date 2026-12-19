import React, { useState } from "react";
import { request } from "./Session";
import type { Source, Report, Row } from "./main";

type Sheet = {
  sheet: number;
  kind: string;
  header?: number;
  fields?: Record<string, number>;
  visibility: string;
};
type Line = {
  line_no: string;
  sources: Source[];
  conflicts: string[];
  sheet_no: number | null;
  row_no: number | null;
};
export type MappingData = Partial<
  Record<"documents" | "packing" | "ecus" | "d365", { sheets: Sheet[] }>
>;
const files = {
  documents: "Chứng từ",
  packing: "Packing List",
  d365: "D365",
  ecus: "ECUS",
};
function column(index: number) {
  let name = "";
  while (index > 0) {
    index--;
    name = String.fromCharCode(65 + (index % 26)) + name;
    index = Math.floor(index / 26);
  }
  return name;
}
export function Mapping({
  report,
  open,
}: {
  report: Report;
  open: (row: Row) => void;
}) {
  const orders = Array.from(
    new Set(report.rows.map((r) => r.evidence.invoice.data.po).filter(Boolean)),
  );
  const [po, setPo] = useState(orders[0] ?? "");
  const [lines, setLines] = useState<Line[]>();
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const sheets = (Object.keys(files) as (keyof MappingData)[]).flatMap((k) =>
    (report.manifest[k]?.sheets ?? []).map((s) => ({ ...s, file: files[k] })),
  );
  async function search() {
    setBusy(true);
    setError("");
    setLines(undefined);
    try {
      setLines(
        (
          await request("/runs/" + report.id + "/lookup", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ po }),
          })
        ).lines,
      );
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="mapping">
      <summary>Mapping dữ liệu và tra cứu D365</summary>
      <p>
        Phiên bản #{report.id} · Mở từng sheet để xem tên trường nội bộ và cột
        Excel. Sheet chưa nhận diện cần kiểm tra riêng.
      </p>
      <div className="sheetList">
        {sheets.map((s) => (
          <details key={s.file + s.sheet}>
            <summary>
              {s.file} · Sheet {s.sheet} ·{" "}
              {s.kind === "unknown" ? "Cần kiểm tra" : s.kind}
            </summary>
            <p>
              {s.visibility} · Hàng tiêu đề {s.header ?? "—"}
            </p>
            {Object.entries(s.fields ?? {}).map(([field, n]) => (
              <span key={field}>
                <b>{column(n)}</b> → {field}
              </span>
            ))}
          </details>
        ))}
      </div>
      {report.manifest.pages?.map((p, i) => (
        <p key={i}>
          PDF {p.file} · Trang {p.page} → {p.kind} · Trang logic {i + 1}
        </p>
      ))}
      <p>
        Invoice và PL ghép theo PO + Item. D365 giữ từng PO + Line. ECUS tra
        theo Item → Part Number.
      </p>
      <form
        className="bar"
        onSubmit={(e) => {
          e.preventDefault();
          void search();
        }}
      >
        <label>
          PO D365
          <input
            list="orders"
            maxLength={100}
            required
            disabled={busy}
            value={po}
            onChange={(e) => {
              setPo(e.target.value);
              setLines(undefined);
              setError("");
            }}
          />
        </label>
        <datalist id="orders">
          {orders.map((o) => (
            <option key={o} value={o} />
          ))}
        </datalist>
        <button disabled={busy || !po.trim()}>
          {busy ? "Đang tra…" : "Tra toàn bộ Line"}
        </button>
        {lines && (
          <strong role="status">
            {lines.length
              ? lines.length +
                " Line · " +
                lines.filter((l) => l.row_no === null).length +
                " chưa ghép"
              : "Không tìm thấy PO trong phiên bản này."}
          </strong>
        )}
      </form>
      {error && <p role="alert">{error}</p>}
      {!!lines?.length && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Line",
                  "Invoice",
                  "Sheet / hàng",
                  "Mã hàng",
                  "Tên hàng",
                  "MFG Part",
                  "Manufacturer ID",
                  "SL",
                  "ĐVT",
                  "Đơn giá",
                  "Tiền",
                  "Loại tiền",
                  "Xung đột",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {lines.flatMap((l) => {
                const row = report.rows.find(
                  (r) => r.sheet_no === l.sheet_no && r.row_no === l.row_no,
                );
                return l.sources.map((s) => (
                  <tr key={l.line_no + "-" + s.sheet + "-" + s.row}>
                    <td>{l.line_no}</td>
                    <td>
                      {row ? (
                        <button className="link" onClick={() => open(row)}>
                          Mở {row.sheet_no}/{row.row_no}
                        </button>
                      ) : (
                        "Chưa ghép"
                      )}
                    </td>
                    <td>
                      {s.sheet} / {s.row}
                    </td>
                    {[
                      "item",
                      "name",
                      "mfg",
                      "manufacturer",
                      "qty",
                      "unit",
                      "price",
                      "amount",
                      "currency",
                    ].map((k) => (
                      <td key={k}>{s.data[k] || "—"}</td>
                    ))}
                    <td>{l.conflicts.join(", ") || "—"}</td>
                  </tr>
                ));
              })}
            </tbody>
          </table>
        </div>
      )}
    </details>
  );
}
