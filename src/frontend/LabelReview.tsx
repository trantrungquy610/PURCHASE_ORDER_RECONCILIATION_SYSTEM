import React, { useState } from "react";
import { request } from "./Session";
type Entry = {
  sheet: number;
  row: number;
  version: number;
  item: string;
  verified: boolean;
  kind: string;
  page: number;
  sha256: string;
};
type Metric = { exact_rate?: number; cer?: number };
export type Scores = Record<
  string,
  {
    verified: number;
    detected: number;
    baseline: Metric;
    draft: Metric;
    regressions?: number;
  }
>;
export type Assessment = { entries: Entry[]; scores: Scores };
function percent(n?: number) {
  return n === undefined ? "—" : (100 * n).toFixed(1) + "%";
}
export function ScoresView({ scores }: { scores: Scores }) {
  return (
    <div>
      {Object.entries(scores).map(([kind, s]) => (
        <p key={kind}>
          <b>
            {kind === "packing"
              ? "Packing List"
              : kind === "invoice"
                ? "Invoice"
                : "Chưa phân loại"}
          </b>{" "}
          · {s.verified}/{s.detected} nhãn{" "}
          {s.verified > 0 && (
            <>
              {" "}
              · Gốc → nháp · Đúng toàn mã {percent(
                s.baseline.exact_rate,
              )} → {percent(s.draft.exact_rate)} · CER {percent(s.baseline.cer)}{" "}
              → {percent(s.draft.cer)} · Sai mới {s.regressions}
            </>
          )}
        </p>
      ))}
    </div>
  );
}

export function LabelReview({
  id,
  assessment,
  pages,
  close,
  update,
}: {
  id: number;
  assessment: Assessment;
  pages: { file: number; size: number[]; rows: { box: number[] }[][] }[];
  close: () => void;
  update: (a: Assessment) => void;
}) {
  const { entries, scores } = assessment;
  const [index, select] = useState(
    Math.max(
      0,
      entries.findIndex((e) => !e.verified),
    ),
  );
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const entry = entries[index];
  const page = pages[entry.sheet - 1];
  const [x, y, right, bottom] = page.rows[entry.row - 1][2].box;
  async function save(item: string | null) {
    setBusy(true);
    setError("");
    try {
      const next: Assessment = await request("/extractions/" + id + "/labels", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          page: entry.sheet,
          row: entry.row,
          version: entry.version,
          item,
        }),
      });
      update(next);
      if (item) {
        let i = next.entries.findIndex((e, n) => !e.verified && n > index);
        if (i < 0) i = next.entries.findIndex((e) => !e.verified);
        if (i >= 0) select(i);
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  function download() {
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(entries, null, 2)], {
        type: "application/json",
      }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = "ocr-labels-" + id + ".json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return (
    <section className="ocr">
      <div className="bar">
        <h2>Xác minh mã hàng · OCR #{id}</h2>
        <button disabled={busy} onClick={close}>
          Về bản OCR
        </button>
      </div>
      <ScoresView scores={scores} />
      <p>
        Đọc trực tiếp từ ảnh. Nếu khó đọc, bỏ qua ô đó. Nhãn chỉ dùng để chấm
        OCR, lưu riêng với bản đối chiếu.
      </p>
      <select
        aria-label="Ô cần xác minh"
        disabled={busy}
        value={index}
        onChange={(e) => {
          select(+e.target.value);
          setError("");
        }}
      >
        {entries.map((e, i) => (
          <option key={i} value={i}>
            {e.verified ? "✓ " : ""}Tệp {pages[e.sheet - 1].file} · {e.kind} ·
            Trang {e.page} · Dòng {e.row}
          </option>
        ))}
      </select>
      <svg
        style={{
          display: "block",
          width: "100%",
          maxWidth: 540,
          marginBlock: 18,
        }}
        aria-label="Ảnh mã hàng"
        viewBox={[x, y, right - x, bottom - y].join(" ")}
      >
        <image
          href={"/api/extractions/" + id + "/pages/" + entry.sheet}
          width={page.size[0]}
          height={page.size[1]}
          preserveAspectRatio="none"
        />
      </svg>
      <form
        key={index + "-" + entry.version}
        onSubmit={(e) => {
          e.preventDefault();
          void save(String(new FormData(e.currentTarget).get("item")));
        }}
      >
        <label>
          Mã đọc từ ảnh
          <input
            required
            autoComplete="off"
            name="item"
            disabled={busy}
            maxLength={160}
            defaultValue={entry.item}
          />
        </label>
        <button disabled={busy}>Xác minh và tiếp tục</button>
        {entry.verified && (
          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={() => void save(null)}
          >
            Rút nhãn
          </button>
        )}
      </form>
      {error && <p role="alert">{error}</p>}
      <button className="quiet" disabled={busy} onClick={download}>
        Tải nhãn JSON riêng tư
      </button>
    </section>
  );
}
