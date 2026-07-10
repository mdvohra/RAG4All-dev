import { getDefaultCollection, uploadDocument } from "../api";
import { getConfig, getState, patchState } from "../state";
import { el, showToast } from "../ui/helpers";
import {
  buildUploadZoneContent,
  setupDropZone,
  validateSelectedFiles,
} from "@shared/upload-zone";
import { renderDatabasePanel } from "./database";

export function renderDocumentsStep(container: HTMLElement, onNext: () => void) {
  const config = getConfig();
  container.innerHTML = "";
  const h2 = el("h2");
  h2.textContent = "Upload documents";
  const p = el("p", "step-desc");
  p.textContent = "Add PDFs, Office files, CSV, JSON, and text. Processing runs in the background.";

  const zone = el("div", "upload-zone");
  zone.id = "uploadZone";
  const fileInput = el("input") as HTMLInputElement;
  fileInput.type = "file";
  zone.appendChild(buildUploadZoneContent("Choose files or drag here", fileInput));
  setupDropZone(zone, fileInput, "upload-zone");

  const status = el("div");
  const adminLink = el("p", "step-desc");
  adminLink.innerHTML = `Manage documents anytime at <a href="${config.adminUrl}" target="_blank">${config.adminUrl}</a>.`;

  const btnUpload = el("button", "btn");
  btnUpload.textContent = "Upload selected";
  btnUpload.onclick = async () => {
    const files = fileInput.files;
    const err = validateSelectedFiles(files);
    if (err) {
      showToast(err);
      return;
    }
    btnUpload.disabled = true;
    try {
      let cid = getState().collectionId;
      if (!cid) {
        cid = await getDefaultCollection(config);
        patchState({ collectionId: cid });
      }
      for (const file of files!) {
        await uploadDocument(config, cid!, file);
      }
      patchState({ documentsUploaded: true });
      status.textContent = `Uploaded ${files!.length} file(s). Processing in background.`;
      showToast("Upload complete");
      fileInput.value = "";
    } catch (e) {
      showToast((e as Error).message);
    }
    btnUpload.disabled = false;
  };

  const btnNext = el("button", "btn secondary");
  btnNext.textContent = "Continue";
  btnNext.onclick = () => onNext();

  container.append(h2, p, zone, btnUpload, status, adminLink);
  renderDatabasePanel(container);
  container.appendChild(btnNext);
}
