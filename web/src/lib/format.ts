export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function formatTime(iso: string | null): string {
  return iso ? new Date(iso).toLocaleString() : "–";
}

const ERRORS: Record<string, string> = {
  corrupt_file: "The file is damaged",
  encrypted_pdf: "The PDF is password protected",
  too_many_pages: "More than 500 pages",
  image_too_large: "The image is too large",
  type_mismatch: "The contents do not match the file type",
  checksum_mismatch: "The upload was altered in transit",
  processing_timeout: "Processing took too long",
  retries_exhausted: "Processing kept failing",
  object_missing: "The uploaded file is missing",
};

export function describeError(code: string | null): string {
  return code ? (ERRORS[code] ?? code) : "";
}
