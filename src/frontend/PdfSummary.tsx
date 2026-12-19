import React from "react";
import { ScoresView, type Scores } from "./LabelReview";
type Checks = Record<string, string>;
export type Summary = {
  scores: Scores;
  revision: number;
  pages: number;
  edits: number;
  previous?: number;
};
export type Preview = {
  summary: Summary;
  rows: { sheet: number; row: number; checks: Checks }[];
};
export function PdfSummary({
  summary,
  checks,
  open,
}: {
  summary: Summary;
  checks: Checks[];
  open: (key: string) => void;
}) {
  const total = checks.length;
  const cards = [
    ["po", "PO"],
    ["line", "Line D365"],
    ["packing", "Khóa PL"],
    ["ecus", "Mã ECUS"],
    ["arithmetic", "SL × giá"],
    ["amount", "Tiền D365"],
  ];
  return (
    <section className="pdfSummary">
      <h2>Tổng hợp OCR và đối chiếu</h2>
      <p>
        {summary.pages} trang · OCR v{summary.revision} · {summary.edits} thay
        đổi đã lưu trước đối chiếu
      </p>
      <ScoresView scores={summary.scores} />
      <p>Chỉ chấm mã trên nhãn đã xác minh. CER càng thấp càng tốt.</p>
      <div className="stats">
        {cards.map(([key, title]) => {
          const count = checks.filter((c) => c[key] === "MATCH").length;
          return (
            <button
              type="button"
              key={key}
              disabled={count === total}
              onClick={() => open(key)}
            >
              {title}
              <strong>
                {count}/{total}
              </strong>
              <progress
                value={count}
                max={total}
                style={{ width: "100%", accentColor: "#00867a" }}
              />
              {count === total
                ? "Đã khớp"
                : "Xem " + (total - count) + " dòng cần kiểm tra →"}
            </button>
          );
        })}
      </div>
      {summary.previous !== undefined && (
        <p>
          Line khớp từ lần trước đến lần này · {summary.previous} →{" "}
          {checks.filter((c) => c.line === "MATCH").length}
        </p>
      )}
      <small>
        Mỗi chỉ số đếm dòng Invoice khớp riêng tiêu chí đó. Dòng thiếu căn cứ so
        sánh cũng cần kiểm tra.
      </small>
    </section>
  );
}
