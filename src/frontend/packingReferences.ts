import type { MappingData } from "./Mapping";
import type { Source } from "./main";

export function column(index: number) {
  let name = "";
  while (index > 0) {
    index--;
    name = String.fromCharCode(65 + (index % 26)) + name;
    index = Math.floor(index / 26);
  }
  return name;
}

const fields: Record<string, string> = {
  po: "Số PO",
  item: "Mã hàng",
  description: "Mô tả",
  unit: "Đơn vị",
  qty: "Số lượng",
  net: "Khối lượng tịnh",
  gross: "Khối lượng cả bì",
  package: "Số kiện",
  mfg: "Mã linh kiện",
  name: "Tên hàng",
  manufacturer: "Mã nhà sản xuất",
  vendor: "Nhà cung cấp",
  origin: "Xuất xứ",
  factor: "Hệ số quy đổi",
  local_name: "Tên hàng tiếng Việt",
  group: "Nhóm hàng",
  production: "Mã sản xuất",
  dvt2: "Đơn vị thứ hai",
  license: "Giấy phép",
  notes: "Ghi chú",
};

// Only describe a direct A1 link as a single source. Never evaluate formulas.
const directLink = /^=\s*\+?\s*((?:'(?:[^']|'')+'|[^\s'!()+*/^&=,;:<>"]+)!\$?[a-z]{1,3}\$?[1-9]\d*)\s*$/i;

export function packingReferences(pl: Source, manifest: MappingData) {
  // A separate PL workbook has its own sheet numbering.
  const sheet = pl.file_sheet ?? pl.sheet;
  const columns = (manifest.packing ?? manifest.documents)?.sheets.find(
    (s) => s.sheet === sheet && s.kind === "packing",
  )?.fields;
  return Object.entries(pl.formulas)
    .filter(([, formula]) => formula.includes("!"))
    .sort(([a], [b]) => (columns?.[a] ?? Infinity) - (columns?.[b] ?? Infinity))
    .map(([key, formula]) => {
      const index = columns?.[key];
      return {
        key,
        field: fields[key] ?? key,
        cell: index ? column(index) + pl.row : "hàng " + pl.row,
        formula,
        source: directLink.exec(formula)?.[1],
      };
    });
}
