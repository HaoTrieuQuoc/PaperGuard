import fs from "node:fs/promises";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const templatePath = "templete.xlsx";
const metadataPath = process.argv[2] ?? "output/eccv2024_metadata.json";
const outputPath = process.argv[3] ?? "output/eccv2024_papers_metadata.xlsx";
const previewPath = outputPath.replace(/\.xlsx$/i, "_preview.png");

const rows = JSON.parse(await fs.readFile(metadataPath, "utf8"));
const input = await FileBlob.load(templatePath);
const workbook = await SpreadsheetFile.importXlsx(input);
const sheet = workbook.worksheets.getItem("Trang tính1");

const header = [["Name", "DOI", "Year", "Fields", "Type paper", "Number page", "Note", "Nguồn"]];
const values = rows.map((row) => [
  row.name ?? null,
  row.doi ?? null,
  row.year ?? null,
  row.fields ?? "Computer Vision",
  row.type_paper ?? "Conference",
  row.number_page ?? null,
  row.note ?? null,
  row.source ?? "https://eccv.ecva.net/virtual/2024/papers.html",
]);

sheet.getRange("A1:H1").values = header;

const lastRow = Math.max(values.length + 1, 2);
const originalDataLastRow = 33;

if (values.length > 0) {
  sheet.getRange("A2:H2").copyTo(sheet.getRange(`A2:H${lastRow}`), "formats");
  sheet.getRange(`A2:H${lastRow}`).values = values;
}

if (lastRow < originalDataLastRow) {
  sheet.getRange(`A${lastRow + 1}:H${originalDataLastRow}`).clear({ applyTo: "contents" });
}

for (const table of [...sheet.tables.items]) {
  table.delete();
}

const tableLastRow = Math.max(lastRow, 2);
const table = sheet.tables.add(`A1:H${tableLastRow}`, true, "ECCV2024Papers");
table.style = "TableStyleMedium2";
table.showFilterButton = true;

sheet.getRange(`A1:H${tableLastRow}`).format.font = { name: "Arial", size: 10 };
sheet.getRange("A1:H1").format.font = { name: "Arial", size: 10, bold: true, color: "#FFFFFF" };
sheet.getRange("A1:H1").format.fill = "#4472C4";
sheet.getRange(`A1:H${tableLastRow}`).format.verticalAlignment = "center";
sheet.getRange(`A2:A${tableLastRow}`).format.wrapText = false;
sheet.getRange(`B2:B${tableLastRow}`).format.wrapText = false;
sheet.getRange(`G2:H${tableLastRow}`).format.wrapText = false;
sheet.getRange(`C2:C${tableLastRow}`).format.numberFormat = "0";
sheet.getRange(`F2:F${tableLastRow}`).format.numberFormat = "0";
sheet.getRange("A:A").format.columnWidth = 72;
sheet.getRange("B:B").format.columnWidth = 28;
sheet.getRange("C:C").format.columnWidth = 10;
sheet.getRange("D:D").format.columnWidth = 18;
sheet.getRange("E:E").format.columnWidth = 16;
sheet.getRange("F:F").format.columnWidth = 14;
sheet.getRange("G:G").format.columnWidth = 38;
sheet.getRange("H:H").format.columnWidth = 60;
sheet.freezePanes.freezeRows(1);

workbook.recalculate();

const check = await workbook.inspect({
  kind: "table",
  range: `A1:H${Math.min(tableLastRow, 12)}`,
  include: "values,formulas",
  tableMaxRows: 12,
  tableMaxCols: 8,
});
console.log(check.ndjson);

const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
  options: { useRegex: true, maxResults: 300 },
  summary: "final formula error scan",
});
console.log(errors.ndjson);

try {
  const preview = await workbook.render({
    sheetName: "Trang tính1",
    range: `A1:H${Math.min(tableLastRow, 40)}`,
    scale: 1,
    format: "png",
  });
  await fs.writeFile(previewPath, new Uint8Array(await preview.arrayBuffer()));
  console.log(`Preview ${previewPath}`);
} catch (error) {
  console.warn(`Preview skipped: ${error.message}`);
}

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
console.log(`Saved ${outputPath}`);
