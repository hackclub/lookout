/**
 * `Content-Disposition` for saving a published video under a name the caller
 * picks (`/api/media/:id/download.mp4?name=...`).
 *
 * The name comes from a query string anyone can write, so a link to Lookout
 * could otherwise hand someone a file named after anything. What stops that
 * from being useful to an attacker:
 * - the extension is always `.mp4`, whatever the name ends in, and the bytes
 *   are always the session's own compiled video;
 * - path separators and the characters Windows refuses in file names become
 *   `-`, so the name can't point anywhere but the downloads folder;
 * - control and format characters are dropped, which takes out CR/LF (header
 *   injection) and the bidi overrides that make `x\u202Eexe.mp4` display as
 *   `x4pm.exe`.
 */

const MAX_NAME_LENGTH = 100;
const FALLBACK_NAME = "timelapse";

export function downloadFileName(requested: string | undefined): string {
  const base = Array.from(
    (requested ?? "")
      .normalize("NFC")
      .replace(/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/gu, "")
      .replace(/[/\\:*?"<>|]+/g, "-")
      .replace(/\s+/g, " ")
      .replace(/\.mp4$/i, "")
      .trim(),
  )
    .slice(0, MAX_NAME_LENGTH)
    .join("")
    .replace(/^[\s.]+|[\s.]+$/g, "");

  return `${base || FALLBACK_NAME}.mp4`;
}

/**
 * An `attachment` disposition carrying the name both ways: `filename*`
 * (RFC 5987, UTF-8) for every current browser, and a plain-ASCII `filename`
 * for anything that only reads that one.
 */
export function attachmentDisposition(fileName: string): string {
  const ascii = fileName.replace(/[^\x20-\x7e]|["\\%]/g, "_");
  const encoded = encodeURIComponent(fileName).replace(
    /['()*]/g,
    (c) => `%${c.charCodeAt(0).toString(16).toUpperCase()}`,
  );
  return `attachment; filename="${ascii}"; filename*=UTF-8''${encoded}`;
}
