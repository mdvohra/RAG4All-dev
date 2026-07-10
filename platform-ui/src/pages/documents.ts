import { api, getDefaultCollectionId } from "../api";
import type { TenantContext } from "../api/tenant-context";
import { documentDeletePath, documentsPath } from "../api/tenant-context";
import { renderAppLayout, type Me } from "../layouts/AppLayout";
import { el, statusBadge } from "../ui/helpers";
import { showToast } from "../ui/toast";
import {
  SUPPORTED_LABELS,
  buildUploadZoneContent,
  fileTypeLabel,
  setupDropZone,
  validateSelectedFiles,
} from "@shared/upload-zone";

interface Doc {
  id: string;
  filename: string;
  status: string;
  error_message?: string | null;
  created_at?: string | null;
}

export async function renderDocumentsContent(ctx?: TenantContext) {
  const content = el("div");
  if (!ctx?.tenantId) {
    content.append(el("h1", "page-title", "Knowledge base"));
  }

  const zone = el("div", "drop-zone");
  const fileInput = el("input") as HTMLInputElement;
  fileInput.type = "file";
  zone.appendChild(buildUploadZoneContent("Choose files or drag here", fileInput));
  setupDropZone(zone, fileInput);

  const uploadBtn = el("button", "btn btn-primary", "Upload");
  uploadBtn.style.marginTop = "12px";
  const tableHost = el("div");
  tableHost.style.marginTop = "24px";

  uploadBtn.onclick = async () => {
    const files = fileInput.files;
    const err = validateSelectedFiles(files);
    if (err) {
      showToast(err, "error");
      return;
    }
    uploadBtn.disabled = true;
    try {
      const cid = await getDefaultCollectionId(ctx);
      for (const file of files!) {
        const fd = new FormData();
        fd.append("file", file);
        fd.append("metadata", "{}");
        await api(documentsPath(ctx || {}, cid), { method: "POST", body: fd });
      }
      showToast("Upload complete");
      fileInput.value = "";
      await loadTable(tableHost, cid, ctx);
    } catch (e) {
      showToast((e as Error).message, "error");
    }
    uploadBtn.disabled = false;
  };

  content.append(zone, uploadBtn, tableHost);

  try {
    const cid = await getDefaultCollectionId(ctx);
    await loadTable(tableHost, cid, ctx);
  } catch {
    tableHost.append(el("p", "empty-state", "Could not load documents."));
  }

  return content;
}

export async function renderDocuments(me: Me) {
  const content = await renderDocumentsContent();
  return renderAppLayout(me, content, "/app/documents");
}

async function loadTable(host: HTMLElement, collectionId: string, ctx?: TenantContext) {
  host.innerHTML = "";
  const docs = await api(documentsPath(ctx || {}, collectionId)) as Doc[];
  if (!docs.length) {
    const empty = el("div", "empty-state card");
    empty.append(
      el("p", "", "No documents yet"),
      el("p", "help-text", `Upload ${SUPPORTED_LABELS.toLowerCase()} to build your knowledge base.`)
    );
    host.appendChild(empty);
    return;
  }

  const table = el("table", "table");
  const thead = el("thead");
  const headRow = el("tr");
  ["Filename", "Type", "Status", "Date", "Actions"].forEach((h) => headRow.appendChild(el("th", "", h)));
  thead.appendChild(headRow);

  const tbody = el("tbody");
  docs.forEach((doc) => {
    const tr = el("tr");
    const typeCell = el("td");
    typeCell.innerHTML = `<span class="file-type-badge">${fileTypeLabel(doc.filename)}</span>`;
    const statusCell = el("td");
    statusCell.innerHTML = `<span class="badge ${statusBadge(doc.status)}">${doc.status}</span>`;
    if (doc.error_message && doc.status === "failed") {
      statusCell.append(el("div", "help-text", doc.error_message));
    }
    const date = doc.created_at ? new Date(doc.created_at).toLocaleDateString() : "—";
    const actions = el("td");
    const del = el("button", "btn btn-danger btn-sm", "Delete");
    del.onclick = async () => {
      if (!confirm(`Delete ${doc.filename}?`)) return;
      try {
        await api(documentDeletePath(ctx || {}, doc.id), { method: "DELETE" });
        showToast("Deleted");
        await loadTable(host, collectionId, ctx);
      } catch (e) {
        showToast((e as Error).message, "error");
      }
    };
    actions.appendChild(del);
    tr.append(el("td", "", doc.filename), typeCell, statusCell, el("td", "", date), actions);
    tbody.appendChild(tr);
  });

  table.append(thead, tbody);
  host.appendChild(table);
}
