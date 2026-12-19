import React from "react";

const confusions: Record<string, string> = {
  O: "0",
  "0": "O",
  I: "1",
  "1": "I",
  B: "8",
  "8": "B",
  S: "5",
  "5": "S",
  Z: "2",
  "2": "Z",
};
type Reading = { text: string; score: number };
function key(text: string) {
  return text.toUpperCase().replace(/\s+/g, "");
}

function difference(a: string, b: string) {
  let start = 0,
    end = 0;
  while (start < a.length && a[start] === b[start]) start++;
  while (
    end < Math.min(a.length, b.length) - start &&
    a[a.length - end - 1] === b[b.length - end - 1]
  )
    end++;
  return (
    <code>
      {a.slice(0, start)}
      <del>{a.slice(start, a.length - end)}</del>
      <ins>{b.slice(start, b.length - end)}</ins>
      {a.slice(a.length - end)}
    </code>
  );
}

export function ItemSuggestions({
  cell,
  value,
  locked,
  apply,
}: {
  cell: Reading & { expanded?: Reading; use_expanded?: boolean };
  value: string;
  locked: boolean;
  apply: (next: string) => void;
}) {
  const base = key(cell.text);
  const wide = key(cell.expanded?.text ?? "");
  const chars = Array.from(value);
  const options = chars.flatMap((char, i) => {
    const next = confusions[char.toUpperCase()];
    if (!next) return [];
    const copy = chars.slice();
    copy[i] = next;
    return [
      <button
        type="button"
        className="quiet"
        disabled={locked}
        key={i}
        onClick={() => apply(copy.join(""))}
      >
        Vị trí {i + 1} · {char} → {next}
      </button>,
    ];
  });
  return (
    <section className="itemSuggestions">
      <b>Kiểm tra ký tự mã hàng</b>
      {cell.expanded && wide && wide !== base && (
        <div>
          <p>
            OCR mở rộng · {Math.round(cell.expanded.score * 100)}%{" "}
            {cell.use_expanded ? "· Đã dùng khi tạo nháp" : "· Cần kiểm tra"}
          </p>
          {difference(base, wide)}
        </div>
      )}
      {!locked && (
        <div className="itemActions">
          {wide && wide !== base && value !== wide && (
            <button type="button" className="quiet" onClick={() => apply(wide)}>
              Dùng OCR mở rộng
            </button>
          )}
          {base && value !== base && (
            <button type="button" className="quiet" onClick={() => apply(base)}>
              Dùng OCR gốc
            </button>
          )}
        </div>
      )}
      {!locked && options.length > 0 && (
        <details>
          <summary>Ký tự dễ nhầm ({options.length})</summary>
          <p>
            Đếm từ 1 trong ô hiện tại. Chỉ chọn sau khi xem ảnh. Mỗi lần bấm
            thay một ký tự, chưa lưu.
          </p>
          <div className="itemActions">{options}</div>
        </details>
      )}
    </section>
  );
}
