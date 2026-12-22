import { api, type DocumentOut, type UploadResponse } from "../api/client";

export const MAX_BYTES = 50 * 1024 * 1024;
export const ACCEPTED = ["application/pdf", "image/png", "image/jpeg"];

export function validateFile(file: { type: string; size: number }): string | null {
  if (!ACCEPTED.includes(file.type)) return "Only PDF, PNG and JPG files are supported";
  if (file.size === 0) return "The file is empty";
  if (file.size > MAX_BYTES) return "The file is larger than 50 MB";
  return null;
}

export async function sha256Hex(data: ArrayBuffer): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** A semaphore: at most `limit` of the wrapped tasks run at once. */
export function limiter(limit: number): <T>(task: () => Promise<T>) => Promise<T> {
  let active = 0;
  const waiting: (() => void)[] = [];
  return async (task) => {
    if (active >= limit) await new Promise<void>((resolve) => waiting.push(resolve));
    else active++;
    try {
      return await task();
    } finally {
      const next = waiting.shift();
      if (next) next(); // hand the slot straight over
      else active--;
    }
  };
}

function sendToStorage(
  target: NonNullable<UploadResponse["upload"]>,
  file: File,
  onProgress: (fraction: number) => void,
): Promise<void> {
  const form = new FormData();
  for (const [name, value] of Object.entries(target.fields)) form.append(name, value);
  form.append("file", file); // must come last for S3
  // XMLHttpRequest, because fetch cannot report upload progress.
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onload = () =>
      xhr.status < 300 ? resolve() : reject(new Error(`Storage refused the file (${xhr.status})`));
    xhr.onerror = () => reject(new Error("Network error while uploading"));
    xhr.open("POST", target.url);
    xhr.send(form);
  });
}

export async function uploadFile(
  file: File,
  onProgress: (fraction: number) => void,
): Promise<DocumentOut> {
  const created = await api<UploadResponse>("/v1/uploads", {
    method: "POST",
    body: {
      filename: file.name,
      size_bytes: file.size,
      content_type: file.type,
      sha256: await sha256Hex(await file.arrayBuffer()),
    },
  });
  if (!created.upload) return created.document; // already in this workspace
  await sendToStorage(created.upload, file, onProgress);
  return api<DocumentOut>(`/v1/uploads/${created.document.id}/complete`, { method: "POST" });
}
