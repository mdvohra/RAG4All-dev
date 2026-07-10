export interface FileType {
  ext: string;
  label: string;
  group: "document" | "spreadsheet" | "data" | "text" | "web";
}

export const SUPPORTED_FILE_TYPES: FileType[] = [
  { ext: ".pdf", label: "PDF", group: "document" },
  { ext: ".docx", label: "Word", group: "document" },
  { ext: ".pptx", label: "PowerPoint", group: "document" },
  { ext: ".xlsx", label: "Excel", group: "spreadsheet" },
  { ext: ".csv", label: "CSV", group: "data" },
  { ext: ".json", label: "JSON", group: "data" },
  { ext: ".txt", label: "Text", group: "text" },
  { ext: ".md", label: "Markdown", group: "text" },
  { ext: ".markdown", label: "Markdown", group: "text" },
  { ext: ".html", label: "HTML", group: "web" },
  { ext: ".htm", label: "HTML", group: "web" },
];

export const ACCEPT_STRING = SUPPORTED_FILE_TYPES.map((t) => t.ext).join(",");

export const SUPPORTED_LABELS =
  "PDF, Word, Excel, PowerPoint, CSV, JSON, and text files";

/** Unique badge labels for the upload zone (deduped). */
export const FILE_TYPE_BADGES = [
  "PDF",
  "Word",
  "Excel",
  "PowerPoint",
  "CSV",
  "JSON",
  "Text",
];

export function fileExtension(filename: string): string {
  const lower = filename.toLowerCase();
  for (const t of SUPPORTED_FILE_TYPES.sort((a, b) => b.ext.length - a.ext.length)) {
    if (lower.endsWith(t.ext)) return t.ext;
  }
  return "";
}

export function fileTypeLabel(filename: string): string {
  const ext = fileExtension(filename);
  const match = SUPPORTED_FILE_TYPES.find((t) => t.ext === ext);
  return match?.label ?? (ext.replace(".", "").toUpperCase() || "File");
}

export function isSupportedFile(filename: string): boolean {
  return fileExtension(filename) !== "";
}
