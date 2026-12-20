import React, { useState } from "react";

export type TrashEntry = {
  kind: "job" | "draft";
  id: number;
  label: string;
  deleted_at: string;
  revision: number | null;
};
export function Trash({
  items,
  busy,
  reload,
  restore,
}: {
  items: TrashEntry[];
  busy: boolean;
  reload: () => void;
  restore: (item: TrashEntry) => void;
}) {
  const [filter, setFilter] = useState("");
  const [query, setQuery] = useState("");
  const visible = items.filter(
    (t) =>
      (!filter || filter === t.kind) &&
      (t.label + " #" + t.id)
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  return (
    <>
      <div className="bar">
        <h1>Thùng rác</h1>
        <button className="quiet" disabled={busy} onClick={reload}>
          Làm mới
        </button>
      </div>
      <p>
        Khôi phục bộ để xem lại tài liệu và lịch sử. Bản nháp đã xóa riêng sẽ
        vẫn ở thùng rác sau khi khôi phục bộ.
      </p>
      <section>
        <div className="bar">
          <input
            type="search"
            aria-label="Tìm trong thùng rác"
            placeholder="Mã bộ hoặc ID"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <select
            aria-label="Loại dữ liệu"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            <option value="">Tất cả</option>
            <option value="job">Bộ chứng từ</option>
            <option value="draft">Bản nháp OCR</option>
          </select>
          <small>
            {visible.length} / {items.length} mục
          </small>
        </div>
        {!visible.length && !busy && (
          <p>
            {items.length ? "Không tìm thấy mục phù hợp." : "Thùng rác trống."}
          </p>
        )}
        {visible.map((t) => (
          <div className="bar trashEntry" key={t.kind + t.id}>
            <div>
              <b>{t.label}</b>
              <div>
                {t.kind === "job" ? "Bộ chứng từ" : "Bản nháp OCR"} #{t.id}
                {t.kind === "draft" ? " · v" + t.revision : ""}
              </div>
            </div>
            <span>
              Đã xóa lúc {new Date(t.deleted_at).toLocaleString("vi-VN")}
            </span>
            <button disabled={busy} onClick={() => restore(t)}>
              Khôi phục
            </button>
          </div>
        ))}
      </section>
    </>
  );
}
