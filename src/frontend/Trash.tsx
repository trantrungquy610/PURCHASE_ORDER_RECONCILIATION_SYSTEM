import React, { useRef, useState } from "react";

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
  purge,
}: {
  items: TrashEntry[];
  busy: boolean;
  reload: () => void;
  restore: (item: TrashEntry) => void;
  purge: (item: TrashEntry, label: string) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [target, setTarget] = useState<TrashEntry>();
  const [label, setLabel] = useState("");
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
            {t.kind === "job" && (
              <button
                className="danger"
                disabled={busy}
                onClick={() => {
                  setTarget(t);
                  setLabel("");
                  dialog.current?.showModal();
                }}
              >
                Xóa vĩnh viễn
              </button>
            )}
          </div>
        ))}
      </section>
      <dialog ref={dialog} className="purge" aria-labelledby="purge-title">
        <h2 id="purge-title">Xóa vĩnh viễn bộ #{target?.id}?</h2>
        <p>
          Tất cả bản nháp, ảnh OCR, nhãn, kết quả đối chiếu và lịch sử của bộ
          này sẽ bị xóa. <strong>Không thể khôi phục.</strong> Các tệp gốc
          trên máy vẫn được giữ nguyên.
        </p>
        <label>
          Nhập đúng mã bộ <strong>{target?.label}</strong> để xác nhận
          <input
            autoComplete="off"
            value={label}
            onChange={(e) => setLabel(e.target.value)}
          />
        </label>
        <div className="bar">
          <button className="quiet" onClick={() => dialog.current?.close()}>
            Hủy
          </button>
          <button
            className="danger"
            disabled={busy || !target || label !== target.label}
            onClick={() => {
              if (!target) return;
              dialog.current?.close();
              purge(target, label);
            }}
          >
            Xác nhận xóa vĩnh viễn
          </button>
        </div>
      </dialog>
    </>
  );
}
