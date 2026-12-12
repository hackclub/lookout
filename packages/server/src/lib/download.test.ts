import { describe, expect, it } from "vitest";
import { attachmentDisposition, downloadFileName } from "./download.js";

describe("downloadFileName", () => {
  it("keeps an ordinary name and adds the extension", () => {
    expect(downloadFileName("My cool project")).toBe("My cool project.mp4");
  });

  it("falls back when there is no usable name", () => {
    expect(downloadFileName(undefined)).toBe("timelapse.mp4");
    expect(downloadFileName("  ...  ")).toBe("timelapse.mp4");
    expect(downloadFileName("\u202E\u0000")).toBe("timelapse.mp4");
  });

  it("always ends in .mp4, whatever extension was asked for", () => {
    expect(downloadFileName("setup.exe")).toBe("setup.exe.mp4");
    expect(downloadFileName("clip.MP4")).toBe("clip.mp4");
  });

  it("can't name a path", () => {
    expect(downloadFileName("../../etc/passwd")).toBe("-..-etc-passwd.mp4");
    expect(downloadFileName("C:\\Windows\\x")).toBe("C-Windows-x.mp4");
  });

  it("drops line breaks and bidi overrides", () => {
    expect(downloadFileName("a\r\nSet-Cookie: x=1")).toBe("aSet-Cookie- x=1.mp4");
    expect(downloadFileName("invoice\u202Eexe")).toBe("invoiceexe.mp4");
  });

  it("caps the length without splitting a character", () => {
    const name = downloadFileName("😀".repeat(500));
    expect(name).toBe(`${"😀".repeat(100)}.mp4`);
  });
});

describe("attachmentDisposition", () => {
  it("carries an ASCII fallback and the UTF-8 name", () => {
    expect(attachmentDisposition("Café 100%.mp4")).toBe(
      `attachment; filename="Caf_ 100_.mp4"; filename*=UTF-8''Caf%C3%A9%20100%25.mp4`,
    );
  });

  it("encodes the characters RFC 5987 reserves", () => {
    expect(attachmentDisposition("it's (done)*.mp4")).toContain(
      "filename*=UTF-8''it%27s%20%28done%29%2A.mp4",
    );
  });
});
