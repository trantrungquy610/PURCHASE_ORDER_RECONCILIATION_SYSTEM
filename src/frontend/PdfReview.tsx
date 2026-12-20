import React, { useEffect, useState, type FormEvent } from "react";
import { request } from "./Session";
import { ItemSuggestions } from "./ItemSuggestions";
import "./pdf.css";
import { PdfSummary, type Preview } from "./PdfSummary";
import { LabelReview, type Assessment, ScoresView } from "./LabelReview";

type Kind = "unknown" | "invoice" | "packing";
type Version = {
  id: number;
  created_at: string;
  revision: number;
  run_id: number | null;
};
type Cell = {
  refined?: string;
  text: string;
  score: number;
  box: number[];
  merged?: boolean;
  expanded?: { text: string; score: number };
  use_expanded?: boolean;
};
type Raw = {
  file: number;
  page: number;
  kind: Kind;
  signals: string[];
  language: string;
  size: number[];
  header: Record<string, Cell>;
  rows: Cell[][];
};
type Page = { kind: Kind; header: Record<string, string>; rows: string[][] };
type Draft = Version & {
  assessment: Assessment;
  original: Raw[];
  working: Page[];
  fields: Record<Kind, string[]>;
  history: {
    revision: number;
    actor: string;
    note: string;
    created_at: string;
    changes: unknown[];
  }[];
};
const roles = {
  unknown: "Chưa xác định",
  invoice: "Invoice",
  packing: "Packing List",
};
const names: Record<string, string> = {
  no: "STT",
  po: "PO",
  item: "Mã hàng",
  description: "Mô tả",
  qty: "Số lượng",
  unit: "Đơn vị",
  origin: "Xuất xứ",
  price: "Đơn giá",
  amount: "Thành tiền",
  net: "Khối lượng tịnh",
  gross: "Cả bì",
  package: "Kiện",
  mfg: "MFG Part Number",
  invoice_no: "Số Invoice",
  date: "Ngày",
  vendor: "Nhà cung cấp",
  buyer: "Người mua",
  currency: "Tiền tệ",
  total: "Tổng tiền",
};
function flagged(c: Cell | undefined, value: string) {
  return (
    !!c &&
    !c.merged &&
    (!value ||
      !!c.refined ||
      c.score < 0.9 ||
      (!!c.expanded && c.text !== c.expanded.text))
  );
}
export function PdfReview({
  job,
  initialId,
  trashed,
  done,
}: {
  job: number;
  initialId?: number;
  trashed: (id: number) => void;
  done: () => void;
}) {
  const [versions, setVersions] = useState<Version[]>([]),
    [record, setRecord] = useState<Draft>();
  const [pages, setPages] = useState<Page[]>([]),
    [index, setIndex] = useState(0),
    [row, setRow] = useState(0);
  const [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [selected, setSelected] = useState<Cell>(),
    [note, setNote] = useState("");
  const [scan, setScan] = useState(false);
  const [preview, setPreview] = useState<Preview>();
  const [criterion, setCriterion] = useState("");
  const [labeling, setLabeling] = useState(false);
  const dirty =
    !!record && JSON.stringify(record.working) !== JSON.stringify(pages);
  const url = "/jobs/" + job + "/extractions";
  async function task(label: string, run: () => Promise<void>) {
    setBusy(label);
    setError("");
    try {
      await run();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  function focusPage(n: number, r = 0) {
    setIndex(n);
    setRow(r);
    setSelected(undefined);
  }
  async function load(id?: number, keep = false) {
    const list: Version[] = await request(url);
    setVersions(list);
    if (!list.length) {
      setScan(true);
      return;
    }
    const next: Draft = await request("/extractions/" + (id ?? list[0].id));
    setRecord(next);
    setPreview(undefined);
    setPages(next.working);
    setNote("");
    setScan(false);
    if (!keep) focusPage(0);
  }
  useEffect(() => {
    void task("Đang tải bản OCR…", () => load(initialId));
  }, []);
  function removeDraft() {
    if (
      !record ||
      record.run_id ||
      busy ||
      dirty ||
      !window.confirm(
        "Đưa bản nháp OCR #" +
          record.id +
          " (v" +
          record.revision +
          ") vào thùng rác? Ảnh, nhãn và lịch sử sửa sẽ được giữ để khôi phục.",
      )
    )
      return;
    void task("Đang chuyển vào thùng rác…", async () => {
      await request(
        "/extractions/" + record.id + "?revision=" + record.revision,
        { method: "DELETE" },
      );
      trashed(record.id);
    });
  }
  useEffect(() => {
    if (!dirty) return;
    const guard = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = true;
    };
    const navigation = (event: MouseEvent) => {
      if (
        event.target instanceof Element &&
        event.target.closest("nav button,header button") &&
        !window.confirm("Bỏ các chỉnh sửa OCR chưa lưu?")
      ) {
        event.stopPropagation();
        event.preventDefault();
      }
    };
    window.addEventListener("beforeunload", guard);
    document.addEventListener("click", navigation, true);
    return () => {
      window.removeEventListener("beforeunload", guard);
      document.removeEventListener("click", navigation, true);
    };
  }, [dirty]);
  function upload(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const body = new FormData(e.currentTarget);
    void task(
      "Đang đọc ảnh, phân loại và tách từng ô. Vui lòng giữ trang này mở…",
      async () => {
        const result = await request(url, { method: "POST", body });
        await load(result.id);
      },
    );
  }
  function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!record) return;
    void task("Đang lưu…", async () => {
      await request("/extractions/" + record.id, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ revision: record.revision, note, pages }),
      });
      await load(record.id, true);
    });
  }
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!record || dirty) return;
    const body = new FormData(e.currentTarget);
    body.set("revision", String(record.revision));
    void task("Đang đối chiếu với D365 và ECUS…", async () => {
      await request("/extractions/" + record.id + "/confirm", {
        method: "POST",
        body,
      });
      done();
    });
  }
  const page = pages[index],
    raw = record?.original[index],
    cells = raw?.rows[row];
  const locked = !!busy || !!record?.run_id;
  const columns = record?.fields[page?.kind] ?? [];
  // Serial numbers are a review hint only. Never assign a D365 line here.
  const opposite = page?.kind === "invoice" ? "packing" : "invoice";
  const peers = pages.flatMap((p, i) =>
    p.kind === opposite ? p.rows.map((values, n) => ({ values, i, n })) : [],
  );
  const hints =
    page?.rows.map((values) => {
      const exact = peers.some(
        (other) =>
          values[1] &&
          values[2] &&
          values[1] === other.values[1] &&
          values[2] === other.values[2],
      );
      if (exact) return null;
      const same = peers.filter(
        (other) => values[0] && values[0] === other.values[0],
      );
      return { peer: same.length === 1 ? same[0] : undefined };
    }) ?? [];
  const hint = hints[row];
  const alerts = (page?.rows ?? []).flatMap((values, n) =>
    hints[n] || columns.some((_, i) => flagged(raw?.rows[n]?.[i], values[i]))
      ? [n]
      : [],
  );
  const image = "/api/extractions/" + record?.id + "/pages/" + (index + 1);
  const box =
    selected?.box ??
    (cells
      ? [cells[0].box[0], cells[0].box[1], cells[8].box[2], cells[0].box[3]]
      : undefined);
  function update(change: (next: Page) => void) {
    setPreview(undefined);
    const next = structuredClone(page);
    change(next);
    setPages(pages.map((p, i) => (i === index ? next : p)));
  }
  function field(
    k: string,
    c: Cell | undefined,
    v: string,
    onValue: (value: string) => void,
  ) {
    return (
      <label
        key={k}
        className={
          (c && flagged(c, v) ? "flagged " : "") +
          (k === "description" || k === "item" ? "wide" : "")
        }
      >
        {names[k] ?? k}{" "}
        <small>
          {c?.merged ? "Ô gộp" : c ? Math.round(c.score * 100) + "%" : ""}
        </small>
        <input
          disabled={locked}
          maxLength={1000}
          value={v}
          onFocus={() => setSelected(c)}
          onChange={(e) => onValue(e.target.value)}
        />
        {c && <span>OCR · {c.text || "—"}</span>}
        {c?.refined && (
          <span>
            Nháp · {c.refined} ·{" "}
            {k === "po"
              ? "Đọc lại cùng ô, trùng PO thường gặp. Kiểm tra PO gần giống."
              : "Hai vùng màu cùng kết quả, khớp SL × giá."}
          </span>
        )}
      </label>
    );
  }
  if (record && labeling)
    return (
      <LabelReview
        id={record.id}
        assessment={record.assessment}
        pages={record.original}
        close={() => setLabeling(false)}
        update={(assessment) => setRecord({ ...record, assessment })}
      />
    );
  return (
    <section className="ocr">
      <div className="bar">
        <h2>Kiểm tra trích xuất PDF</h2>
        {!!versions.length && (
          <>
            {!!record?.assessment.entries.length && !scan && (
              <button
                className="quiet"
                disabled={!!busy || dirty}
                onClick={() => {
                  setPreview(undefined);
                  setLabeling(true);
                }}
              >
                Xác minh nhãn
              </button>
            )}
            <select
              aria-label="Bản OCR"
              disabled={!!busy || dirty}
              value={record?.id}
              onChange={(e) => {
                const id = +e.target.value;
                void task("Đang tải…", () => load(id));
              }}
            >
              {versions.map((v) => (
                <option key={v.id} value={v.id}>
                  OCR #{v.id} · {v.run_id ? "Đã đối chiếu" : "Bản nháp"} · v
                  {v.revision}
                </option>
              ))}
            </select>
            {record && !record.run_id && !scan && (
              <button
                className="danger"
                disabled={!!busy || dirty}
                onClick={removeDraft}
              >
                Xóa bản nháp
              </button>
            )}
            <button
              className="quiet"
              disabled={!!busy || dirty}
              onClick={() => {
                setPreview(undefined);
                setScan(!scan);
              }}
            >
              {scan ? "Đóng" : "Quét bộ mới"}
            </button>
          </>
        )}
      </div>
      {scan && (
        <form onSubmit={upload}>
          <p>
            Chọn hai PDF có bảng 9 cột theo mẫu SPOX. Thứ tự tệp tùy ý, tối đa 6
            trang và 16 MB mỗi tệp. OCR chạy tại máy.
          </p>
          <div className="files">
            {["first", "second"].map((k, i) => (
              <label key={k}>
                PDF {i + 1}
                <input required type="file" name={k} accept=".pdf" />
              </label>
            ))}
          </div>
          <button disabled={!!busy}>Phân loại và chạy OCR</button>
        </form>
      )}
      {busy && <p role="status">{busy}</p>}
      {error && <p role="alert">{error}</p>}

      {record && page && raw && !scan && (
        <>
          <ScoresView scores={record.assessment.scores} />
          <div className="pageTabs">
            {pages.map((p, i) => (
              <button
                type="button"
                key={i}
                aria-pressed={index === i}
                onClick={() => focusPage(i)}
              >
                Tệp {record.original[i].file} · Trang {record.original[i].page}
                <br />
                {roles[p.kind]} · {p.rows.length} dòng
              </button>
            ))}
          </div>
          <div className="ocrGrid">
            <div className="paper">
              <div className="preview">
                <img src={image} alt="Trang đã căn thẳng" />
                {box && (
                  <div
                    className="marker"
                    style={{
                      left: (100 * box[0]) / raw.size[0] + "%",
                      top: (100 * box[1]) / raw.size[1] + "%",
                      width: (100 * (box[2] - box[0])) / raw.size[0] + "%",
                      height: (100 * (box[3] - box[1])) / raw.size[1] + "%",
                    }}
                  />
                )}
              </div>
              {box && (
                <svg
                  aria-label="Vùng đang kiểm tra"
                  viewBox={[
                    box[0] - 8,
                    box[1] - 8,
                    box[2] - box[0] + 16,
                    box[3] - box[1] + 16,
                  ].join(" ")}
                >
                  <image
                    href={image}
                    width={raw.size[0]}
                    height={raw.size[1]}
                    preserveAspectRatio="none"
                  />
                </svg>
              )}
              <a href={image} target="_blank" rel="noreferrer">
                Mở ảnh trang ở kích thước lớn ↗
              </a>
            </div>
            <div className="ocrPanel">
              <label>
                Loại trang{" "}
                <select
                  disabled={locked}
                  value={page.kind}
                  onChange={(e) =>
                    update((p) => (p.kind = e.target.value as Kind))
                  }
                >
                  {Object.entries(roles).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </label>
              <p>
                Nhận diện ban đầu · {roles[raw.kind]} ·{" "}
                {raw.language === "en" ? "Tiếng Anh" : "Chưa rõ ngôn ngữ"}
                <br />
                {raw.signals
                  .map((t) =>
                    t === "CONTINUATION_GRID" ? "Bảng tiếp nối trang trước" : t,
                  )
                  .join(" · ") || "Thiếu dấu hiệu phân loại"}
              </p>
              <details>
                <summary>Thông tin đầu trang và tổng cộng</summary>
                <div className="editgrid">
                  {Object.keys(page.header).map((k) =>
                    field(k, raw.header[k], page.header[k], (v) =>
                      update((p) => (p.header[k] = v)),
                    ),
                  )}
                </div>
              </details>
              {!page.rows.length ? (
                <p role="alert">
                  Không tách được bảng 9 cột. Hãy kiểm tra chất lượng bản quét.
                </p>
              ) : !columns.length ? (
                <p role="alert">Chọn loại trang để xem các trường.</p>
              ) : (
                <>
                  <div className="bar pager">
                    <button
                      className="quiet"
                      disabled={!row}
                      onClick={() => focusPage(index, row - 1)}
                    >
                      ←
                    </button>
                    <select
                      aria-label="Dòng OCR"
                      value={row}
                      onChange={(e) => focusPage(index, +e.target.value)}
                    >
                      {page.rows.map((values, n) => (
                        <option key={n} value={n}>
                          Dòng {n + 1} / {page.rows.length}{" "}
                          {hints[n]
                            ? " · Lệch khóa"
                            : columns.some((_, j) =>
                                  flagged(raw.rows[n][j], values[j]),
                                )
                              ? " · Kiểm tra"
                              : ""}
                        </option>
                      ))}
                    </select>
                    <button
                      className="quiet"
                      disabled={row + 1 >= page.rows.length}
                      onClick={() => focusPage(index, row + 1)}
                    >
                      →
                    </button>
                  </div>
                  <div className="bar attention">
                    <b>{alerts.length} dòng có cảnh báo trên trang</b>
                    {alerts.some((n) => n !== row) && (
                      <button
                        type="button"
                        className="link"
                        onClick={() =>
                          focusPage(
                            index,
                            alerts.find((n) => n > row) ?? alerts[0],
                          )
                        }
                      >
                        Cảnh báo tiếp theo →
                      </button>
                    )}
                  </div>
                  {hint && (
                    <div className="reviewHint">
                      <b>
                        Chưa thấy cùng PO và mã hàng trong {roles[opposite]}.
                      </b>
                      {hint.peer && (
                        <>
                          <p>
                            Cùng STT trên chứng từ kia · {hint.peer.values[1]} ·{" "}
                            {hint.peer.values[2]}. Kiểm tra ảnh trước khi sửa.
                          </p>
                          <button
                            type="button"
                            className="link"
                            onClick={() => {
                              if (hint.peer)
                                focusPage(hint.peer.i, hint.peer.n);
                            }}
                          >
                            Xem dòng cùng STT →
                          </button>
                        </>
                      )}
                    </div>
                  )}
                  <p>
                    Ô vàng có điểm gốc dưới 90%, thiếu giá trị hoặc các lượt OCR
                    khác nhau. Bấm vào trường để phóng to ảnh. Kiểm tra cả mã
                    dài dù điểm cao.
                  </p>
                  {cells && columns[2] === "item" && (
                    <ItemSuggestions
                      key={index + "-" + row}
                      cell={cells[2]}
                      value={page.rows[row][2]}
                      locked={locked}
                      apply={(value) => {
                        setSelected(cells[2]);
                        update((p) => (p.rows[row][2] = value));
                      }}
                    />
                  )}
                  <div className="editgrid">
                    {[
                      ...columns,
                      ...(page.kind === "invoice" ? ["mfg"] : []),
                    ].map((k, i) =>
                      field(k, cells?.[i], page.rows[row][i], (v) =>
                        update((p) => (p.rows[row][i] = v)),
                      ),
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
          {!record.run_id && (
            <form onSubmit={save} className="bar">
              <input
                aria-label="Lý do sửa OCR"
                placeholder="Lý do chỉnh sửa"
                required
                maxLength={500}
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
              <button disabled={!dirty || locked}>Lưu chỉnh sửa</button>
              {dirty && <b>Chưa lưu</b>}
            </form>
          )}
          <details>
            <summary>Lịch sử chỉnh sửa ({record.history.length})</summary>
            {record.history.map((h) => (
              <div key={h.revision}>
                <b>
                  v{h.revision} · {h.actor} ·{" "}
                  {new Date(h.created_at).toLocaleString("vi-VN")}
                </b>
                <p>{h.note}</p>
                <pre>{JSON.stringify(h.changes, null, 2)}</pre>
              </div>
            ))}
          </details>
          {record.run_id ? (
            <p>
              Đã xác nhận ở lần đối chiếu #{record.run_id}. Bản OCR này chỉ đọc.
            </p>
          ) : (
            <form onSubmit={submit} key={record.id + "-" + record.revision}>
              <h3>Xác nhận và đối chiếu</h3>
              <p>
                Chỉ thực hiện sau khi kiểm tra từng trang. Trường còn trống được
                xử lý là thiếu dữ liệu.
              </p>
              <div className="files" onChange={() => setPreview(undefined)}>
                <label>
                  D365 Open PO
                  <input
                    type="file"
                    name="d365"
                    disabled={locked}
                    required
                    accept=".xlsx"
                  />
                </label>
                <label>
                  ECUS Master
                  <input
                    type="file"
                    name="ecus"
                    disabled={locked}
                    required
                    accept=".xlsx"
                  />
                </label>
              </div>
              <button
                type="button"
                className="quiet"
                disabled={dirty || locked}
                onClick={(e) => {
                  const form = e.currentTarget.form!;
                  for (const input of form.querySelectorAll<HTMLInputElement>(
                    "input[type=file]",
                  ))
                    if (!input.reportValidity()) return;
                  const data = new FormData(form);
                  data.set("revision", String(record.revision));
                  setCriterion("");
                  setPreview(undefined);
                  void task("Đang xem trước…", async () =>
                    setPreview(
                      await request("/extractions/" + record.id + "/preview", {
                        method: "POST",
                        body: data,
                      }),
                    ),
                  );
                }}
              >
                Xem trước đối chiếu
              </button>
              {preview && (
                <>
                  <b>Xem trước · Chưa lưu lần chạy</b>
                  <PdfSummary
                    summary={{
                      ...preview.summary,
                      scores: record.assessment.scores,
                    }}
                    checks={preview.rows.map((r) => r.checks)}
                    open={setCriterion}
                  />
                  {criterion && (
                    <div className="itemActions">
                      {preview.rows
                        .filter((r) => r.checks[criterion] !== "MATCH")
                        .map((r) => (
                          <button
                            key={r.sheet + "-" + r.row}
                            type="button"
                            className="quiet"
                            onClick={() => {
                              focusPage(r.sheet - 1, r.row - 1);
                              document
                                .querySelector(".pageTabs")
                                ?.scrollIntoView();
                            }}
                          >
                            Trang {record.original[r.sheet - 1].page} · Dòng{" "}
                            {r.row} · {r.checks[criterion]}
                          </button>
                        ))}
                    </div>
                  )}
                </>
              )}
              <label>
                <input name="confirmed" type="checkbox" required value="true" />{" "}
                Tôi đã kiểm tra loại chứng từ và nội dung OCR trên tất cả các
                trang.
              </label>
              <button
                disabled={
                  dirty ||
                  locked ||
                  pages.some((p) => p.kind === "unknown" || !p.rows.length)
                }
              >
                Xác nhận và chạy đối chiếu
              </button>
              {error && <p role="alert">{error}</p>}
              {busy && <p>{busy}</p>}
            </form>
          )}
        </>
      )}
    </section>
  );
}
