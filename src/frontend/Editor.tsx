import React, { useState, type FormEvent } from "react";
import type { Row, Report, Source } from "./main";

const fields: Record<string, string> = {
  po: "PO",
  item: "Mã hàng",
  unit: "Đơn vị",
  qty: "Số lượng",
  price: "Đơn giá",
  amount: "Thành tiền",
  currency: "Tiền tệ",
  mfg: "MFG Part Number",
};
const address = (s: Source) => s.sheet + "/" + s.row;
function Evidence({
  report,
  source,
  title,
}: {
  report: Report;
  source: Source;
  title: string;
}) {
  const id = report.manifest.extraction_id;
  const size = report.manifest.pages?.[source.sheet - 1]?.size;
  const box = source.ocr?.item?.box;
  if (!id || !source.page) return null;
  const url = "/api/extractions/" + id + "/pages/" + source.sheet;
  return (
    <div>
      <a href={url} target="_blank" rel="noreferrer">
        {title} · Trang {source.page} · Dòng {source.row} ↗
      </a>
      {size && box && (
        <svg
          style={{
            width: "100%",
            maxWidth: 460,
            display: "block",
            marginBlock: 8,
          }}
          aria-label={"Mã hàng " + title}
          viewBox={[box[0], box[1], box[2] - box[0], box[3] - box[1]].join(" ")}
        >
          <image
            href={url}
            width={size[0]}
            height={size[1]}
            preserveAspectRatio="none"
          />
        </svg>
      )}
    </div>
  );
}
type Side = "d365" | "packing";
function target(r: Row, side: Side) {
  const e = r.evidence;
  return side === "d365"
    ? r.selected_line
      ? e.d365[0].sources[0].data.unit
      : ""
    : r.checks.packing === "MATCH"
      ? e.packing[0].data.unit
      : "";
}

export function Editor({
  row,
  report,
  busy,
  save,
}: {
  row: Row;
  report: Report;
  busy: boolean;
  save: (request: object) => void;
}) {
  const e = row.evidence,
    invoice = e.invoice;
  const [a, setA] = useState(invoice.data);
  const [packing, setPacking] = useState<Source | undefined>(
    e.packing.length === 1 ? e.packing[0] : undefined,
  );
  const [b, setB] = useState(packing?.data ?? {});
  const [mode, setMode] = useState<Side | "">("");
  const [factor, setFactor] = useState("");
  const [group, setGroup] = useState(false);
  const [remove, setRemove] = useState(false);
  const pairs = (["d365", "packing"] as Side[]).filter(
    (s) =>
      target(row, s) &&
      invoice.data.unit &&
      target(row, s) !== invoice.data.unit,
  );
  const count = mode
    ? report.rows.filter(
        (r) =>
          r.evidence.invoice.data.unit === invoice.data.unit &&
          target(r, mode) === target(row, mode),
      ).length
    : 0;
  const diff = (source: Source, data: Record<string, string>) =>
    Object.fromEntries(
      Object.entries(data).filter(([k, v]) => v !== (source.data[k] ?? "")),
    );
  const changes = diff(invoice, a),
    packChanges = packing ? diff(packing, b) : {};
  const keysChanged = ["po", "item", "unit"].some(
    (k) => k in changes || k in packChanges,
  );
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const edits = [];
    if (Object.keys(changes).length)
      edits.push({
        kind: "invoice",
        sheet: invoice.sheet,
        row: invoice.row,
        values: changes,
      });
    if (packing && Object.keys(packChanges).length)
      edits.push({
        kind: "packing",
        sheet: packing.sheet,
        row: packing.row,
        values: packChanges,
      });
    save({
      note: form.get("note"),
      edits,
      conversion:
        mode && !keysChanged
          ? {
              sheet: invoice.sheet,
              row: invoice.row,
              side: mode,
              unit: invoice.data.unit,
              target: target(row, mode),
              group,
              factor: remove ? null : factor,
            }
          : null,
    });
  }
  function inputs(
    keys: string[],
    values: Record<string, string>,
    update: (x: Record<string, string>) => void,
  ) {
    return (
      <div className="editgrid">
        {keys.map((k) => (
          <label key={k}>
            {fields[k]}
            <input
              maxLength={160}
              value={values[k] ?? ""}
              onChange={(event) =>
                update({ ...values, [k]: event.target.value })
              }
            />
          </label>
        ))}
      </div>
    );
  }
  return (
    <form className="editor" onSubmit={submit}>
      <h2>Điều chỉnh và chạy lại</h2>
      {invoice.page && (
        <>
          {row.checks.line !== "MATCH" && (
            <p role="status">
              {row.checks.po !== "MATCH"
                ? "Kiểm tra PO trước khi tìm Line."
                : row.checks.line === "REVIEW"
                  ? "Nhiều dòng hoặc dữ liệu xung đột. Kiểm tra từng Line trong nguồn."
                  : "Kiểm tra mã và dấu phân cách. Nếu chứng từ đúng, giữ sai lệch và ghi nhận review."}
            </p>
          )}
          <Evidence report={report} source={invoice} title="Invoice" />
          {packing && (
            <Evidence report={report} source={packing} title="Packing List" />
          )}
        </>
      )}
      <p>
        Giữ nguyên file gốc và lịch sử lần #{report.id}. Lần mới sẽ kiểm tra tất
        cả dòng, chưa có xác nhận.
      </p>
      {!!e.suggestions?.length && (
        <div className="suggest">
          <b>Mã khác chưa được dùng trong cùng PO</b>
          <p>
            Chỉ sử dụng sau khi kiểm tra chứng từ. Trị số trùng chưa chứng minh
            cùng mặt hàng hoặc đơn vị.
          </p>
          {e.suggestions.map((s) => (
            <div key={s.line}>
              <p className={s.ecus_count === 1 ? "MATCH" : "NOT_FOUND"}>
                {s.ecus_count === 0
                  ? "Cảnh báo · Mã đề xuất không có trong ECUS. Đổi mã có thể làm mất mapping hiện tại."
                  : s.ecus_count === 1
                    ? "Có một mã tương ứng trong ECUS."
                    : "Có nhiều bản ghi ECUS, cần kiểm tra."}
              </p>
              <b>
                Line {s.line} · {s.item}
              </b>
              <p>
                Đơn vị {s.unit} · {s.currency} · Độ giống chuỗi{" "}
                {Math.round(100 * s.similarity)}% · {s.equal_numbers.length}/3
                trị số trùng
              </p>
              <button
                type="button"
                onClick={() => setA({ ...a, item: s.item })}
              >
                Điền thử vào Invoice
              </button>
            </div>
          ))}
        </div>
      )}
      <h3>Invoice · {address(invoice)}</h3>
      {inputs(Object.keys(fields), a, setA)}
      {invoice.page &&
        packing &&
        row.checks.packing === "MATCH" &&
        e.packing.length === 1 &&
        address(e.packing[0]) === address(packing) &&
        a.item &&
        changes.item &&
        a.item !== b.item && (
          <button
            type="button"
            className="quiet"
            onClick={() => setB({ ...b, item: a.item })}
          >
            Đã kiểm tra ảnh PL · Điền thử mã vừa sửa vào PL
          </button>
        )}
      <p>
        Thành tiền được kiểm tra riêng. Chỉnh số lượng hoặc đơn giá không thay
        giá trị gốc của công thức.
      </p>
      <label>
        Chọn dòng Packing List
        <select
          value={packing ? address(packing) : ""}
          onChange={(event) => {
            const selected = report.packing_rows.find(
              (s) => address(s) === event.target.value,
            );
            setPacking(selected);
            setB(selected?.data ?? {});
          }}
        >
          <option value="">Không sửa PL</option>
          {report.packing_rows.map((s) => (
            <option key={address(s)} value={address(s)}>
              {address(s)} · {s.data.po} · {s.data.item}
            </option>
          ))}
        </select>
      </label>
      {packing && (
        <>
          {inputs(["po", "item", "unit", "qty"], b, setB)}
          {a.item !== b.item && (
            <button
              type="button"
              className="link"
              onClick={() => setB({ ...b, item: a.item })}
            >
              Điền mã Invoice vào PL đã chọn
            </button>
          )}
          <p>
            PL không tự thay đổi theo Invoice. Chỉ sửa khi có căn cứ cho dòng đã
            chọn.
          </p>
        </>
      )}
      {keysChanged && (
        <p className="suggest">
          Lưu mã hoặc đơn vị mới trước khi quy đổi. Thay đổi PO, mã hoặc đơn vị
          Invoice sẽ bỏ hệ số cũ của dòng.
        </p>
      )}
      {!!pairs.length && !keysChanged && (
        <>
          <label>
            Quy đổi đơn vị
            <select
              value={mode}
              onChange={(event) => {
                setMode(event.target.value as Side | "");
                setGroup(false);
                setRemove(false);
                setFactor("");
              }}
            >
              <option value="">Giữ quy tắc hiện tại</option>
              {pairs.map((s) => (
                <option key={s} value={s}>
                  Invoice → {s === "d365" ? "D365" : "PL"} · {invoice.data.unit}{" "}
                  → {target(row, s)}
                </option>
              ))}
            </select>
          </label>
          {mode && (
            <>
              <label>
                1 {invoice.data.unit} bằng bao nhiêu {target(row, mode)}?
                <input
                  required={!remove}
                  disabled={remove}
                  type="text"
                  inputMode="decimal"
                  maxLength={40}
                  placeholder="Nhập hệ số đã xác minh"
                  value={factor}
                  onChange={(event) =>
                    setFactor(event.target.value.replace(",", "."))
                  }
                />
              </label>
              <p>
                Số lượng nhân hệ số, đơn giá chia hệ số. Ghi nguồn xác minh
                trong lý do. Nếu đổi mã hoặc đơn vị, chạy lại trước khi áp dụng.
              </p>
              <label>
                <input
                  type="checkbox"
                  checked={group}
                  onChange={(event) => setGroup(event.target.checked)}
                />{" "}
                Áp dụng cho tất cả {count} dòng cùng cặp đơn vị, kể cả khác PO
                trong bộ này
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={remove}
                  onChange={(event) => setRemove(event.target.checked)}
                />{" "}
                Gỡ hệ số đã xác nhận
              </label>
            </>
          )}
        </>
      )}
      <label>
        Lý do và căn cứ
        <input name="note" required maxLength={500} />
      </label>
      {invoice.page && keysChanged && (
        <div className="suggest">
          {(
            [
              ["Invoice", invoice, changes],
              ["PL", packing, packChanges],
            ] as const
          ).map(
            ([name, source, delta]) =>
              source &&
              Object.entries(delta).map(([k, v]) => (
                <p key={name + k}>
                  {name} · {fields[k]} · {source.data[k] || "—"} → {v}
                </p>
              )),
          )}
          <label>
            <input
              type="checkbox"
              required
              key={JSON.stringify([
                changes,
                packChanges,
                packing && address(packing),
              ])}
            />{" "}
            Tôi đã xác minh các thay đổi với chứng từ.
          </label>
        </div>
      )}
      <button disabled={busy}>
        {busy ? "Đang đối chiếu…" : "Lưu phiên bản và chạy lại"}
      </button>
    </form>
  );
}
