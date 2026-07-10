import { ACCEPT_STRING, FILE_TYPE_BADGES, SUPPORTED_LABELS, isSupportedFile } from "./file-types";

export { ACCEPT_STRING, FILE_TYPE_BADGES, SUPPORTED_LABELS, isSupportedFile, fileTypeLabel } from "./file-types";

export function renderFileTypeBadges(): HTMLElement {
  const row = document.createElement("div");
  row.className = "file-types";
  FILE_TYPE_BADGES.forEach((label) => {
    const badge = document.createElement("span");
    badge.className = "file-type-badge";
    badge.textContent = label;
    row.appendChild(badge);
  });
  return row;
}

export function setupDropZone(
  zone: HTMLElement,
  fileInput: HTMLInputElement,
  zoneClass: "drop-zone" | "upload-zone" = "drop-zone",
): void {
  zone.addEventListener("dragover", (e) => {
    e.preventDefault();
    zone.classList.add("drag");
  });
  zone.addEventListener("dragleave", () => zone.classList.remove("drag"));
  zone.addEventListener("drop", (e) => {
    e.preventDefault();
    zone.classList.remove("drag");
    if (e.dataTransfer?.files.length) fileInput.files = e.dataTransfer.files;
  });
  void zoneClass;
}

export function validateSelectedFiles(files: FileList | null): string | null {
  if (!files?.length) return "Select files first";
  for (const file of files) {
    if (!isSupportedFile(file.name)) {
      return `Unsupported file type: ${file.name}. ${SUPPORTED_LABELS} supported.`;
    }
  }
  return null;
}

export function buildUploadZoneContent(
  prompt: string,
  fileInput: HTMLInputElement,
): DocumentFragment {
  const frag = document.createDocumentFragment();
  frag.append(
    Object.assign(document.createElement("p"), { textContent: prompt }),
    renderFileTypeBadges(),
    Object.assign(document.createElement("p"), {
      className: "help-text",
      textContent: `${SUPPORTED_LABELS} supported.`,
    }),
    fileInput,
  );
  fileInput.accept = ACCEPT_STRING;
  fileInput.multiple = true;
  return frag;
}
